import insightface
import numpy as np
import threading
import onnxruntime as ort

class FaceRecognizer:
    def __init__(self, threshold=0.45):
        self.db = {}
        self.threshold = threshold
        self.lock = threading.Lock()

        # ✅ FORCE CUDA - Check available providers first
        print("[FaceRecognizer] Available ONNX providers:", ort.get_available_providers())
        
        # Set providers with CUDA priority
        providers = ['CUDAExecutionProvider', 'CPUExecutionProvider']
        
        try:
            self.app = insightface.app.FaceAnalysis(
                name="buffalo_l",
                providers=providers
            )
            self.app.prepare(ctx_id=0, det_size=(640, 640))
            print("[FaceRecognizer] ✅ Initialized with GPU")
        except Exception as e:
            print(f"[FaceRecognizer] ⚠️ GPU init failed, using CPU: {e}")
            self.app = insightface.app.FaceAnalysis(
                name="buffalo_l",
                providers=['CPUExecutionProvider']
            )
            self.app.prepare(ctx_id=-1, det_size=(640, 640))

    def identify(self, img):
        """Identify face in image"""
        try:
            # Add dimension check
            if img is None or img.size == 0:
                return None
            
            # Ensure minimum size for face detection
            h, w = img.shape[:2]
            if h < 50 or w < 50:
                return None
            
            faces = self.app.get(img)
            if not faces:
                return None

            emb = faces[0].embedding
            best, dist = None, 1e9

            with self.lock:
                for pid, embs in self.db.items():
                    for e in embs:
                        d = np.linalg.norm(emb - e)
                        if d < dist and d < self.threshold:
                            best, dist = pid, d

                if best:
                    self.db[best].append(emb)
                    return best

                pid = f"person_{len(self.db) + 1}"
                self.db[pid] = [emb]
                return pid
        except Exception as e:
            print(f"[FaceRecognizer ERROR] {e}")
            return None