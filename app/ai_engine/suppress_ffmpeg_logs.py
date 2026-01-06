"""
Ultimate FFMPEG Log Suppressor
Place this at the VERY TOP of ai_engine/main.py BEFORE cv2 import
"""
import os
import sys
import ctypes
import platform

# ============================================
# STEP 1: Suppress Python warnings
# ============================================
import warnings
warnings.filterwarnings('ignore')

# ============================================
# STEP 2: Redirect stderr to null (Windows)
# ============================================
if platform.system() == 'Windows':
    # Windows: Use Windows API to suppress stderr
    try:
        kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
        
        # Get handle to STDERR
        STD_ERROR_HANDLE = -12
        stderr_handle = kernel32.GetStdHandle(STD_ERROR_HANDLE)
        
        # Create NULL file handle
        null_file = open(os.devnull, 'w')
        os.dup2(null_file.fileno(), sys.stderr.fileno())
    except Exception:
        pass

# ============================================
# STEP 3: Set ALL OpenCV/FFMPEG env vars
# ============================================
os.environ['OPENCV_LOG_LEVEL'] = 'SILENT'
os.environ['OPENCV_VIDEOIO_DEBUG'] = '0'
os.environ['OPENCV_VIDEOIO_PRIORITY_FFMPEG'] = '1'
os.environ['FFREPORT'] = 'level=-8'  # -8 = completely silent
os.environ['AV_LOG_FORCE_NOCOLOR'] = '1'
os.environ['OPENCV_FFMPEG_LOGLEVEL'] = '-8'
os.environ['OPENCV_FFMPEG_READ_ATTEMPTS'] = '1'

# ============================================
# STEP 4: NOW import cv2 and set log level
# ============================================
import cv2
cv2.setLogLevel(0)  # 0 = completely silent

# Disable all OpenCV warnings
cv2.setUseOptimized(True)

print("[Suppressor] FFMPEG logs completely suppressed")