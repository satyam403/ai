#!/usr/bin/env python3
"""
Test single Reolink camera connection
Run this BEFORE starting the full system
"""

import subprocess

# Test URLs (order: SUB first, then MAIN)
test_urls = [
    "rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_01_sub",
    "rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_02_sub",
    "rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_03_main",
]

print("=" * 60)
print("🧪 Testing Reolink Camera Streams")
print("=" * 60)

for i, url in enumerate(test_urls, 1):
    cam_path = url.split("@")[1]
    print(f"\n[Test {i}/{len(test_urls)}] Testing: {cam_path}")

    cmd = [
        "ffmpeg",
        "-loglevel", "error",          # 🔥 hide banner, show real errors
        "-rtsp_transport", "tcp",
        "-an",                          # 🔥 disable audio
        "-fflags", "nobuffer",
        "-flags", "low_delay",
        "-probesize", "32",
        "-analyzeduration", "0",
        "-i", url,
        "-frames:v", "5",
        "-f", "null",
        "-"
    ]

    try:
        result = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=12,
            text=True
        )

        if result.returncode == 0:
            print(f"✅ SUCCESS: {cam_path}")
            print("   This URL is WORKING ✔")

            stderr = result.stderr.lower()

            if "hevc" in stderr or "h265" in stderr:
                print("   ⚠️ Codec: HEVC (H.265) – NOT ideal for AI")
            elif "h264" in stderr:
                print("   ✅ Codec: H.264 – PERFECT for AI")

            break  # stop after first working stream

        else:
            print(f"❌ FAILED: {cam_path}")
            print(f"   Error: {result.stderr.strip()[:300]}")

    except subprocess.TimeoutExpired:
        print(f"⏱️ TIMEOUT: {cam_path}")
        print("   RTSP handshake failed (network / auth / codec issue)")

    except Exception as e:
        print(f"❌ ERROR: {e}")

print("\n" + "=" * 60)
print("Test complete!")
print("=" * 60)
