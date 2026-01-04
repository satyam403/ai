from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse, FileResponse
from typing import Optional
from pydantic import BaseModel
import cv2
import asyncio
import logging
import shutil
import tempfile
import os
import subprocess

from ...config.database import get_database
from ...core.camera_config import CAMERAS
from ...services.webrtc_service import webrtc_service

router = APIRouter()
logger = logging.getLogger(__name__)


class WebRTCOffer(BaseModel):
    sdp: str
    type: str


@router.get("/cameras")
async def get_all_cameras(
    status: Optional[str] = None,
    db = Depends(get_database)
):
    query = {}
    if status:
        query["status"] = status

    cameras = await db.cameras.find(query).to_list(100)
    formatted = []

    for cam in cameras:
        formatted.append({
            "id": cam.get("camera_id"),                
            "name": cam.get("name"),
            "location": cam.get("location"),
            "isOnline": cam.get("status") == "online",
            "detectedObjects": [
                f"{cam['stats'].get('persons', 0)} persons",
                f"{cam['stats'].get('vehicles', 0)} vehicles",
            ] if cam.get("stats") else [],
            "rtsp": cam.get("rtsp_url"),
            "camera_db_id": str(cam["_id"]),
            "camera_id": cam.get("camera_id"),
            "type": cam.get("type"),
            "status": cam.get("status", "offline"),
            "last_seen": cam.get("last_seen"),
            "stats": cam.get("stats", {}),
            "thumbnail": f"/api/cameras/{cam['camera_id']}/snapshot",
        })
  
    return formatted


@router.post("/cameras/{camera_id}/webrtc/offer")
async def create_webrtc_offer(camera_id: str, offer: WebRTCOffer):
    """Handle WebRTC offer from client and return answer"""
    
    if camera_id not in CAMERAS:
        raise HTTPException(404, "Camera not found")
    
    cam = CAMERAS[camera_id]
    rtsp_url = cam["rtsp"]
    
    try:
        answer = await webrtc_service.create_peer_connection(
            camera_id=camera_id,
            rtsp_url=rtsp_url,
            offer_sdp=offer.sdp
        )
        return answer
    except Exception as e:
        logger.error(f"WebRTC setup failed for {camera_id}: {e}")
        raise HTTPException(500, f"WebRTC setup failed: {str(e)}")


async def generate_frames_ffmpeg(rtsp_url: str):
    """Generate MJPEG stream using FFmpeg subprocess - handles HEVC properly"""
    
    ffmpeg_path = shutil.which('ffmpeg')
    if not ffmpeg_path:
        logger.error("FFmpeg not found in PATH")
        return
    
    cmd = [
        ffmpeg_path,
        '-rtsp_transport', 'tcp',
        '-i', rtsp_url,
        '-f', 'image2pipe',
        '-vcodec', 'mjpeg',
        '-q:v', '5',
        '-vf', 'scale=640:480',
        '-r', '10',
        'pipe:1'
    ]
    
    process = None
    
    try:
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL
        )
        
        logger.info(f"FFmpeg started for {rtsp_url}")
        
        while True:
            # Read JPEG header (SOI marker: 0xFFD8)
            chunk = await process.stdout.read(2)
            if len(chunk) != 2 or chunk != b'\xff\xd8':
                break
            
            # Read until EOI marker (0xFFD9)
            jpg_data = chunk
            while True:
                byte = await process.stdout.read(1)
                if not byte:
                    break
                jpg_data += byte
                
                if len(jpg_data) >= 2 and jpg_data[-2:] == b'\xff\xd9':
                    break
            
            if len(jpg_data) > 100:  # Valid JPEG should be larger
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + jpg_data + b'\r\n')
            
            await asyncio.sleep(0.01)  # Small delay
            
    except Exception as e:
        logger.error(f"FFmpeg stream error: {e}")
    finally:
        if process:
            try:
                process.terminate()
                await asyncio.wait_for(process.wait(), timeout=2.0)
            except:
                if process:
                    process.kill()
            logger.info("FFmpeg process closed")


@router.get("/cameras/{camera_id}/mjpeg")
async def camera_mjpeg_stream(camera_id: str):
    """MJPEG stream endpoint using FFmpeg - handles HEVC!"""
    
    if camera_id not in CAMERAS:
        raise HTTPException(404, "Camera not found")
    
    rtsp_url = CAMERAS[camera_id]["rtsp"]
    
    return StreamingResponse(
        generate_frames_ffmpeg(rtsp_url),
        media_type="multipart/x-mixed-replace; boundary=frame"
    )


@router.get("/cameras/{camera_id}/snapshot")
async def camera_snapshot(camera_id: str):
    """Get single frame snapshot - most reliable for HEVC streams"""
    
    if camera_id not in CAMERAS:
        raise HTTPException(404, "Camera not found")
    
    rtsp_url = CAMERAS[camera_id]["rtsp"]
    
    # Create temp file
    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.jpg')
    temp_path = temp_file.name
    temp_file.close()
    
    try:
        # Use FFmpeg to grab single frame
        cmd = [
            'ffmpeg',
            '-rtsp_transport', 'tcp',
            '-i', rtsp_url,
            '-frames:v', '1',
            '-q:v', '3',
            '-vf', 'scale=640:480',
            '-y',
            temp_path
        ]
        
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL
        )
        
        await asyncio.wait_for(process.wait(), timeout=10.0)
        
        if os.path.exists(temp_path) and os.path.getsize(temp_path) > 0:
            return FileResponse(
                temp_path,
                media_type="image/jpeg",
                background=lambda: os.unlink(temp_path) if os.path.exists(temp_path) else None
            )
        else:
            raise HTTPException(500, "Failed to capture snapshot")
            
    except asyncio.TimeoutError:
        if os.path.exists(temp_path):
            os.unlink(temp_path)
        raise HTTPException(500, "Snapshot timeout")
    except Exception as e:
        if os.path.exists(temp_path):
            os.unlink(temp_path)
        logger.error(f"Snapshot error: {e}")
        raise HTTPException(500, f"Snapshot failed: {str(e)}")