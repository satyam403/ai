import asyncio
import logging
import subprocess
import numpy as np
from aiortc import RTCPeerConnection, RTCSessionDescription, VideoStreamTrack
from av import VideoFrame
from fractions import Fraction
import av

logger = logging.getLogger(__name__)

class FFmpegVideoTrack(VideoStreamTrack):
    """Video track using FFmpeg for reliable RTSP streaming"""
    
    def __init__(self, rtsp_url: str, camera_id: str):
        super().__init__()
        self.rtsp_url = rtsp_url
        self.camera_id = camera_id
        self._timestamp = 0
        self._container = None
        self._stream = None
        self._process = None
        
    async def _start_ffmpeg(self):
        """Start FFmpeg process to transcode RTSP stream"""
        try:
            # FFmpeg command for HEVC → rawvideo (pipe)
            cmd = [
                'ffmpeg',
                '-rtsp_transport', 'tcp',
                '-i', self.rtsp_url,
                '-f', 'rawvideo',
                '-pix_fmt', 'rgb24',
                '-s', '640x480',
                '-r', '10',  # 10 FPS for stability
                '-an',  # No audio
                'pipe:1'
            ]
            
            self._process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
            )
            
            logger.info(f"[{self.camera_id}] FFmpeg started")
            
        except Exception as e:
            logger.error(f"[{self.camera_id}] FFmpeg start failed: {e}")
            raise
    
    async def recv(self):
        """Read frame from FFmpeg pipe"""
        
        if self._process is None:
            await self._start_ffmpeg()
        
        try:
            # Read raw frame data (640x480x3 = 921600 bytes)
            frame_size = 640 * 480 * 3
            data = await asyncio.wait_for(
                self._process.stdout.read(frame_size),
                timeout=2.0
            )
            
            if len(data) != frame_size:
                raise Exception("Incomplete frame data")
            
            # Convert bytes to numpy array
            frame = np.frombuffer(data, dtype=np.uint8).reshape((480, 640, 3))
            
        except (asyncio.TimeoutError, Exception) as e:
            logger.warning(f"[{self.camera_id}] Frame read error: {e}, restarting FFmpeg")
            await self._restart_ffmpeg()
            
            # Return black frame
            frame = np.zeros((480, 640, 3), dtype=np.uint8)
        
        # Create VideoFrame
        video_frame = VideoFrame.from_ndarray(frame, format="rgb24")
        video_frame.pts = self._timestamp
        video_frame.time_base = Fraction(1, 10)  # 10 fps
        
        self._timestamp += 1
        
        return video_frame
    
    async def _restart_ffmpeg(self):
        """Restart FFmpeg process"""
        await self.stop()
        await asyncio.sleep(1)
        await self._start_ffmpeg()
    
    async def stop(self):
        """Stop FFmpeg process"""
        if self._process:
            try:
                self._process.terminate()
                await asyncio.wait_for(self._process.wait(), timeout=2.0)
            except:
                if self._process:
                    self._process.kill()
            
            self._process = None
            logger.info(f"[{self.camera_id}] FFmpeg stopped")


class WebRTCService:
    def __init__(self):
        self.pcs = {}
        self.tracks = {}
        
    async def create_peer_connection(self, camera_id: str, rtsp_url: str, offer_sdp: str):
        """Create WebRTC peer connection"""
        
        logger.info(f"[{camera_id}] Creating WebRTC connection")
        
        # Close existing connection
        if camera_id in self.pcs:
            await self._close_connection(camera_id)
        
        pc = RTCPeerConnection()
        
        @pc.on("connectionstatechange")
        async def on_connectionstatechange():
            logger.info(f"[{camera_id}] State: {pc.connectionState}")
            if pc.connectionState in ["failed", "closed"]:
                await self._close_connection(camera_id)
        
        # Create video track with FFmpeg
        video_track = FFmpegVideoTrack(rtsp_url, camera_id)
        pc.addTrack(video_track)
        
        self.pcs[camera_id] = pc
        self.tracks[camera_id] = video_track
        
        # Handle WebRTC signaling
        offer = RTCSessionDescription(sdp=offer_sdp, type="offer")
        await pc.setRemoteDescription(offer)
        
        answer = await pc.createAnswer()
        await pc.setLocalDescription(answer)
        
        logger.info(f"[{camera_id}] WebRTC ready")
        
        return {
            "sdp": pc.localDescription.sdp,
            "type": pc.localDescription.type
        }
    
    async def _close_connection(self, camera_id: str):
        """Close connection for camera"""
        if camera_id in self.tracks:
            await self.tracks[camera_id].stop()
            del self.tracks[camera_id]
        
        if camera_id in self.pcs:
            await self.pcs[camera_id].close()
            del self.pcs[camera_id]
        
        logger.info(f"[{camera_id}] Closed")
    
    async def cleanup(self):
        """Cleanup all connections"""
        logger.info(f"Cleaning up {len(self.pcs)} connections")
        
        # Stop all tracks
        for camera_id in list(self.tracks.keys()):
            await self._close_connection(camera_id)


webrtc_service = WebRTCService()