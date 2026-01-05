import insightface
import numpy as np


class FaceRecognizer:
    def __init__(self):
        self.db = {}

        self.app = insightface.app.FaceAnalysis(
            name="buffalo_l",
            providers=["CUDAExecutionProvider", "CPUExecutionProvider"]
        )
        self.app.prepare(ctx_id=0)

    def identify(self, img):
        faces = self.app.get(img)
        if not faces:
            return None

        emb = faces[0].embedding
        best, dist = None, 1e9

        for pid, embs in self.db.items():
            for e in embs:
                d = np.linalg.norm(emb - e)
                if d < dist and d < 0.45:
                    best, dist = pid, d

        if best:
            self.db[best].append(emb)
            return best

        pid = f"person_{len(self.db) + 1}"
        self.db[pid] = [emb]
        return pid
