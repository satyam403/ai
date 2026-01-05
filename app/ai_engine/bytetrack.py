import numpy as np
from scipy.optimize import linear_sum_assignment

class ByteTracker:
    def __init__(self, iou=0.3, max_age=30):
        self.tracks = {}
        self.next_id = 1
        self.iou = iou
        self.max_age = max_age

    def update(self, detections):
        results = []
        if not self.tracks:
            for d in detections:
                self.tracks[self.next_id] = {"bbox": d, "age": 0}
                results.append((self.next_id, d))
                self.next_id += 1
            return results

        tids = list(self.tracks.keys())
        tboxes = [self.tracks[t]["bbox"] for t in tids]
        iou_mat = np.zeros((len(detections), len(tboxes)))

        for i, d in enumerate(detections):
            for j, t in enumerate(tboxes):
                iou_mat[i, j] = self._iou(d, t)

        rows, cols = linear_sum_assignment(1 - iou_mat)
        matched = set()

        for r, c in zip(rows, cols):
            if iou_mat[r, c] > self.iou:
                tid = tids[c]
                self.tracks[tid]["bbox"] = detections[r]
                self.tracks[tid]["age"] = 0
                results.append((tid, detections[r]))
                matched.add(r)

        for i, d in enumerate(detections):
            if i not in matched:
                self.tracks[self.next_id] = {"bbox": d, "age": 0}
                results.append((self.next_id, d))
                self.next_id += 1

        self._cleanup()
        return results

    def _cleanup(self):
        for t in list(self.tracks.keys()):
            self.tracks[t]["age"] += 1
            if self.tracks[t]["age"] > self.max_age:
                del self.tracks[t]

    @staticmethod
    def _iou(a, b):
        x1,y1,x2,y2 = a
        x1b,y1b,x2b,y2b = b
        xi1,yi1 = max(x1,x1b),max(y1,y1b)
        xi2,yi2 = min(x2,x2b),min(y2,y2b)
        inter = max(0,xi2-xi1)*max(0,yi2-yi1)
        union = (x2-x1)*(y2-y1)+(x2b-x1b)*(y2b-y1b)-inter
        return inter/union if union>0 else 0
