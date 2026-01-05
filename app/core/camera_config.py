CAMERAS = [
  {"id": f"CAM-{str(i).zfill(2)}",
   "rtsp": f"rtsp://192.168.1.51:8554/CAM-{str(i).zfill(2)}"}
  for i in range(1, 17)
]
