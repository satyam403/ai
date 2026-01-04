"""
Flask API Backend - ULTRA LOW LATENCY Version
Run: python api_backend.py
"""

from flask import Flask, jsonify, Response
from flask_cors import CORS
from pymongo import MongoClient
import certifi
from datetime import datetime, timedelta
import cv2
import numpy as np
from collections import defaultdict
import threading
import time
import os
import warnings
from queue import Queue

# Suppress warnings
warnings.filterwarnings('ignore')
os.environ['OPENCV_FFMPEG_LOGLEVEL'] = '-8'

app = Flask(__name__)
CORS(app)

# MongoDB
MONGO_URI = "mongodb+srv://admin_db_user:OpJ9aCK7zWhEAdUk@cluster0.cstw6my.mongodb.net/?retryWrites=true&w=majority&appName=Cluster0"

try:
    client = MongoClient(MONGO_URI, tlsCAFile=certifi.where(), serverSelectionTimeoutMS=5000)
    client.admin.command('ping')
    db = client['office_monitoring']
    print("✅ MongoDB connected!")
except Exception as e:
    print(f"❌ MongoDB failed: {e}")
    exit(1)

sessions_col = db['sessions']
activity_logs_col = db['activity_logs']
phone_events_col = db['phone_events']
employees_col = db['employees']

# Camera URLs
CAMERA_CONFIGS = {
    1: 'rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_01_main',
    2: 'rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_02_main',
    3: 'rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_03_main',
    4: 'rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_04_main',
    5: 'rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_05_main',
    6: 'rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_06_main',
    7: 'rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_07_main',
}

# Face detector
face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')

# Global state - optimized
camera_frames = {}
camera_locks = defaultdict(threading.Lock)
camera_status = {}
camera_caps = {}
last_face_detection = {}  # Cache face detection
cached_faces = {}  # Store detected faces
detected_persons_cache = {}  # Cache DB queries
last_db_query = {}

def create_camera_connection(cam_id, url):
    """Create camera connection - ULTRA LOW LATENCY"""
    try:
        cap = cv2.VideoCapture(url, cv2.CAP_FFMPEG)
        
        # ULTRA LOW LATENCY SETTINGS
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # Minimum buffer
        cap.set(cv2.CAP_PROP_FPS, 25)
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'H264'))
        
        # Disable any internal buffering
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 360)
        
        ret, frame = cap.read()
        if ret and frame is not None:
            return cap, frame
        
        cap.release()
        return None, None
        
    except Exception as e:
        return None, None

def create_dummy_frame(cam_id, message):
    """Create dummy frame"""
    frame = np.zeros((360, 640, 3), dtype=np.uint8)
    frame[:] = (20, 20, 25)
    
    cv2.putText(frame, f"CAM-{cam_id:02d}", (240, 160),
               cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 255, 255), 2)
    cv2.putText(frame, message, (200, 200),
               cv2.FONT_HERSHEY_SIMPLEX, 0.6, (100, 100, 255), 1)
    
    return frame

def detect_faces_fast(frame, cam_id):
    """Detect faces - RUN EVERY 5 FRAMES ONLY"""
    current_time = time.time()
    
    # Use cached faces if recent (< 200ms old)
    if cam_id in last_face_detection:
        if current_time - last_face_detection[cam_id] < 0.2:
            return cached_faces.get(cam_id, [])
    
    # Detect faces - FAST SETTINGS
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    
    faces = face_cascade.detectMultiScale(
        gray,
        scaleFactor=1.3,  # Faster
        minNeighbors=3,   # Faster
        minSize=(50, 50), # Larger minimum
        flags=cv2.CASCADE_SCALE_IMAGE
    )
    
    # Cache results
    cached_faces[cam_id] = faces
    last_face_detection[cam_id] = current_time
    
    return faces

def get_detected_persons(cam_id):
    """Get detected persons - CACHE DB QUERIES"""
    current_time = time.time()
    
    # Use cached data if recent (< 2 seconds old)
    if cam_id in last_db_query:
        if current_time - last_db_query[cam_id] < 2.0:
            return detected_persons_cache.get(cam_id, [])
    
    try:
        ten_min_ago = datetime.now() - timedelta(minutes=10)
        cam_id_str = f'CAM-{cam_id:02d}'
        
        recent_entries = activity_logs_col.find({
            'activity': 'entered',
            'camera_id': cam_id_str,
            'timestamp': {'$gte': ten_min_ago}
        }).sort('timestamp', -1).limit(10)  # Limit results
        
        detected_persons = []
        for entry in recent_entries:
            name = entry['name']
            
            exit_log = activity_logs_col.find_one({
                'name': name,
                'activity': 'exited',
                'camera_id': cam_id_str,
                'timestamp': {'$gte': entry['timestamp']}
            })
            
            if not exit_log:
                # Check phone status
                ongoing_phone = phone_events_col.find_one({
                    'name': name,
                    'end_time': {'$exists': False}
                })
                
                detected_persons.append({
                    'name': name,
                    'has_phone': ongoing_phone is not None
                })
        
        # Cache results
        detected_persons_cache[cam_id] = detected_persons
        last_db_query[cam_id] = current_time
        
        return detected_persons
    except:
        return []

def draw_fast_overlays(frame, cam_id, frame_count):
    """Draw overlays - OPTIMIZED FOR SPEED"""
    try:
        # Detect faces only every 5 frames
        if frame_count % 5 == 0:
            faces = detect_faces_fast(frame, cam_id)
        else:
            faces = cached_faces.get(cam_id, [])
        
        # Get persons only every 10 frames
        if frame_count % 10 == 0:
            detected_persons = get_detected_persons(cam_id)
        else:
            detected_persons = detected_persons_cache.get(cam_id, [])
        
        # Draw face boxes - SIMPLE & FAST
        for idx, (x, y, w, h) in enumerate(faces):
            # Simple rectangle
            cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 100), 2)
            
            # Corner markers
            corner = 15
            thick = 3
            cv2.line(frame, (x, y), (x + corner, y), (0, 255, 100), thick)
            cv2.line(frame, (x, y), (x, y + corner), (0, 255, 100), thick)
            cv2.line(frame, (x + w, y), (x + w - corner, y), (0, 255, 100), thick)
            cv2.line(frame, (x + w, y), (x + w, y + corner), (0, 255, 100), thick)
            
            # Name label
            if idx < len(detected_persons):
                person = detected_persons[idx]
                name = person['name']
                
                cv2.rectangle(frame, (x, y - 25), (x + w, y), (0, 255, 100), -1)
                cv2.putText(frame, name, (x + 5, y - 8), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1)
                
                # Phone indicator
                if person['has_phone']:
                    cv2.circle(frame, (x + w - 10, y - 12), 6, (0, 0, 255), -1)
        
        # Simple header
        cv2.rectangle(frame, (0, 0), (frame.shape[1], 35), (20, 20, 30), -1)
        cv2.putText(frame, f"CAM-{cam_id:02d} | {len(faces)} faces", (10, 22),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
        
        # LIVE
        cv2.circle(frame, (frame.shape[1] - 60, 18), 5, (0, 0, 255), -1)
        cv2.putText(frame, "LIVE", (frame.shape[1] - 45, 22),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)
        
        return frame
        
    except Exception as e:
        return frame

def read_camera_thread(cam_id, url):
    """Dedicated thread per camera - NO BLOCKING"""
    cap = None
    reconnect_attempts = 0
    frame_count = 0
    
    while True:
        try:
            # Connect
            if cap is None:
                cap, test_frame = create_camera_connection(cam_id, url)
                if cap is None:
                    camera_status[cam_id] = 'failed'
                    time.sleep(2)
                    reconnect_attempts += 1
                    if reconnect_attempts > 3:
                        time.sleep(10)
                        reconnect_attempts = 0
                    continue
                
                camera_status[cam_id] = 'connected'
                reconnect_attempts = 0
            
            # Read frame - NO WAIT
            ret, frame = cap.read()
            
            if not ret or frame is None:
                cap.release()
                cap = None
                camera_status[cam_id] = 'reconnecting'
                continue
            
            frame_count += 1
            
            # Already correct size from camera settings
            if frame.shape[:2] != (360, 640):
                frame = cv2.resize(frame, (640, 360))
            
            # Add overlays
            frame_with_overlays = draw_fast_overlays(frame, cam_id, frame_count)
            
            # Store - FAST LOCK
            with camera_locks[cam_id]:
                camera_frames[cam_id] = frame_with_overlays
            
            camera_status[cam_id] = 'active'
            
            # NO SLEEP - MAX SPEED
            
        except Exception as e:
            camera_status[cam_id] = 'error'
            if cap:
                cap.release()
                cap = None
            time.sleep(1)

def grab_camera_frames():
    """Start individual threads for each camera - PARALLEL PROCESSING"""
    
    print("🎥 Starting ULTRA LOW LATENCY mode...")
    print("   Each camera on dedicated thread\n")
    
    threads = []
    
    for cam_id, url in CAMERA_CONFIGS.items():
        # Initialize
        camera_frames[cam_id] = create_dummy_frame(cam_id, "Connecting...")
        camera_status[cam_id] = 'connecting'
        cached_faces[cam_id] = []
        detected_persons_cache[cam_id] = []
        last_face_detection[cam_id] = 0
        last_db_query[cam_id] = 0
        
        # Start dedicated thread
        thread = threading.Thread(
            target=read_camera_thread,
            args=(cam_id, url),
            daemon=True,
            name=f"Camera-{cam_id}"
        )
        thread.start()
        threads.append(thread)
        
        print(f"   ✅ CAM-{cam_id:02d} thread started")
    
    print(f"\n✅ All {len(threads)} camera threads active!\n")

def generate_camera_stream(cam_id):
    """MJPEG stream - MINIMUM LATENCY"""
    while True:
        try:
            # Quick frame grab
            if cam_id in camera_frames:
                with camera_locks[cam_id]:
                    frame = camera_frames[cam_id]
            else:
                frame = create_dummy_frame(cam_id, "Starting...")
            
            # Fast JPEG encode
            ret, buffer = cv2.imencode('.jpg', frame, [
                cv2.IMWRITE_JPEG_QUALITY, 75,
                cv2.IMWRITE_JPEG_OPTIMIZE, 1
            ])
            
            if not ret:
                time.sleep(0.01)
                continue
            
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')
            
            time.sleep(0.04)  # 25 FPS
            
        except GeneratorExit:
            break
        except:
            time.sleep(0.05)

# API Endpoints

@app.route('/api/camera-feed/<int:cam_id>', methods=['GET'])
def camera_feed(cam_id):
    """Stream camera feed"""
    if cam_id not in CAMERA_CONFIGS:
        return jsonify({'error': 'Invalid camera ID'}), 404
    
    return Response(
        generate_camera_stream(cam_id),
        mimetype='multipart/x-mixed-replace; boundary=frame'
    )

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check"""
    try:
        client.admin.command('ping')
        return jsonify({
            'status': 'healthy',
            'database': 'connected',
            'cameras_active': len([c for c in camera_status.values() if c == 'active']),
            'cameras_total': len(CAMERA_CONFIGS),
            'timestamp': datetime.now().isoformat()
        })
    except:
        return jsonify({'status': 'unhealthy', 'database': 'disconnected'}), 500

@app.route('/api/live-status', methods=['GET'])
def live_status():
    """Get active persons"""
    try:
        ten_min_ago = datetime.now() - timedelta(minutes=10)
        
        recent_entries = activity_logs_col.find({
            'activity': 'entered',
            'timestamp': {'$gte': ten_min_ago}
        }).sort('timestamp', -1).limit(50)
        
        active_list = []
        seen_names = set()
        
        for entry in recent_entries:
            name = entry['name']
            if name in seen_names:
                continue
            seen_names.add(name)
            
            exit_log = activity_logs_col.find_one({
                'name': name,
                'activity': 'exited',
                'timestamp': {'$gte': entry['timestamp']}
            })
            
            if not exit_log:
                entry_time = entry['timestamp']
                duration_minutes = int((datetime.now() - entry_time).seconds / 60)
                
                phone_events = list(phone_events_col.find({
                    'name': name,
                    'start_time': {'$gte': entry_time}
                }).limit(20))
                
                phone_minutes = sum([evt.get('duration_seconds', 0) for evt in phone_events]) // 60
                
                ongoing_phone = phone_events_col.find_one({
                    'name': name,
                    'end_time': {'$exists': False}
                })
                
                active_list.append({
                    'name': name,
                    'camera_id': entry.get('camera_id', 'Unknown'),
                    'entry_time': entry_time.strftime('%I:%M %p'),
                    'duration': duration_minutes,
                    'phoneUsage': phone_minutes,
                    'status': 'phone' if ongoing_phone else 'working'
                })
        
        return jsonify(active_list)
        
    except Exception as e:
        return jsonify([])

@app.route('/api/today-stats', methods=['GET'])
def today_stats():
    """Today's stats"""
    try:
        today = datetime.now().date().isoformat()
        sessions = list(sessions_col.find({'date': today}).limit(100))
        
        if not sessions:
            return jsonify({
                'totalPersons': 0,
                'avgDuration': 0,
                'avgPhoneUsage': 0,
                'avgProductivity': 0
            })
        
        total = len(sessions)
        avg_dur = sum([s.get('duration_minutes', 0) for s in sessions]) / total
        avg_phone = sum([s.get('phone_usage_minutes', 0) for s in sessions]) / total
        avg_prod = sum([s.get('work_percentage', 0) for s in sessions]) / total
        
        return jsonify({
            'totalPersons': total,
            'avgDuration': int(avg_dur),
            'avgPhoneUsage': int(avg_phone),
            'avgProductivity': round(avg_prod, 1)
        })
        
    except Exception as e:
        return jsonify({
            'totalPersons': 0,
            'avgDuration': 0,
            'avgPhoneUsage': 0,
            'avgProductivity': 0
        })

@app.route('/api/recent-events', methods=['GET'])
def recent_events():
    """Recent activity"""
    try:
        events = activity_logs_col.find().sort('timestamp', -1).limit(15)
        
        event_list = []
        for evt in events:
            event_list.append({
                'name': evt.get('name', 'Unknown'),
                'event': evt.get('activity', 'unknown').capitalize(),
                'time': evt['timestamp'].strftime('%I:%M %p'),
                'camera': evt.get('camera_id', 'Unknown')
            })
        
        return jsonify(event_list)
        
    except Exception as e:
        return jsonify([])

@app.route('/api/camera-status', methods=['GET'])
def get_camera_status():
    """Camera status"""
    status_list = []
    for cam_id in range(1, 8):
        status_list.append({
            'id': f'CAM-{cam_id:02d}',
            'status': camera_status.get(cam_id, 'unknown'),
            'has_feed': cam_id in camera_frames
        })
    return jsonify(status_list)

if __name__ == '__main__':
    print("\n" + "="*80)
    print("🚀 ULTRA LOW LATENCY Face Detection System")
    print("="*80)
    print("\n⚡ Optimizations:")
    print("   ✅ Dedicated thread per camera (parallel processing)")
    print("   ✅ Face detection every 5 frames (cached)")
    print("   ✅ DB queries cached for 2 seconds")
    print("   ✅ Zero-buffer camera settings")
    print("   ✅ No blocking operations")
    print("   ✅ Fast JPEG encoding")
    print("\n📡 Endpoints:")
    print("   - http://localhost:5000/api/camera-feed/<1-7>")
    print("="*80 + "\n")
    
    # Start camera threads
    grab_camera_frames()
    
    time.sleep(2)
    
    print("="*80)
    print("⚡ ULTRA LOW LATENCY MODE ACTIVE!")
    print("="*80 + "\n")
    
    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)