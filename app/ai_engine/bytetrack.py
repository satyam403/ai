import numpy as np
from scipy.optimize import linear_sum_assignment
import threading

class ByteTracker:
    def __init__(self, iou=0.3, max_age=30):
        """
        :param iou: minimum IOU to match detections to existing tracks
        :param max_age: maximum frames a track can stay unmatched before deletion
        """
        self.tracks = {}      # {track_id: {"bbox": [x1,y1,x2,y2], "age": int}}
        self.next_id = 1
        self.iou = iou
        self.max_age = max_age
        self.lock = threading.Lock()  # Thread-safety

    def update(self, detections):
        """
        Update tracker with new detections.
        :param detections: list of bounding boxes [[x1,y1,x2,y2], ...]
        :return: list of tuples [(track_id, bbox), ...]
        """
        with self.lock:
            results = []

            # If no tracks exist, add all detections as new tracks
            if not self.tracks:
                for d in detections:
                    self.tracks[self.next_id] = {"bbox": d, "age": 0}
                    results.append((self.next_id, d))
                    self.next_id += 1
                return results

            # Prepare cost matrix
            tids = list(self.tracks.keys())
            tboxes = [self.tracks[t]["bbox"] for t in tids]
            iou_mat = np.zeros((len(detections), len(tboxes)), dtype=np.float32)

            for i, d in enumerate(detections):
                for j, t in enumerate(tboxes):
                    iou_mat[i, j] = self._iou(d, t)

            # Hungarian assignment (maximize IOU)
            if iou_mat.size > 0:
                rows, cols = linear_sum_assignment(1 - iou_mat)
            else:
                rows, cols = np.array([]), np.array([])

            matched = set()
            # Update matched tracks
            for r, c in zip(rows, cols):
                if iou_mat[r, c] > self.iou:
                    tid = tids[c]
                    self.tracks[tid]["bbox"] = detections[r]
                    self.tracks[tid]["age"] = 0
                    results.append((tid, detections[r]))
                    matched.add(r)

            # Add unmatched detections as new tracks
            for i, d in enumerate(detections):
                if i not in matched:
                    self.tracks[self.next_id] = {"bbox": d, "age": 0}
                    results.append((self.next_id, d))
                    self.next_id += 1

            # Cleanup old tracks
            self._cleanup()

            return results

    def _cleanup(self):
        """Remove tracks older than max_age"""
        for t in list(self.tracks.keys()):
            self.tracks[t]["age"] += 1
            if self.tracks[t]["age"] > self.max_age:
                del self.tracks[t]

    @staticmethod
    def _iou(a, b):
        """Compute IOU between two bboxes"""
        x1, y1, x2, y2 = a
        x1b, y1b, x2b, y2b = b

        # Ensure valid boxes
        if x2 <= x1 or y2 <= y1 or x2b <= x1b or y2b <= y1b:
            return 0.0

        xi1, yi1 = max(x1, x1b), max(y1, y1b)
        xi2, yi2 = min(x2, x2b), min(y2, y2b)

        inter_width = max(0, xi2 - xi1)
        inter_height = max(0, yi2 - yi1)
        inter_area = inter_width * inter_height

        area_a = (x2 - x1) * (y2 - y1)
        area_b = (x2b - x1b) * (y2b - y1b)
        union_area = area_a + area_b - inter_area

        return inter_area / union_area if union_area > 0 else 0.0
