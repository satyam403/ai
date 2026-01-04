from datetime import datetime


class ByteTracker:
    def __init__(self):
        self.tracks = {}
        self.next_id = 1
        self.max_age = 30
    
    def update(self, detections):
        """Track persons"""
        tracked = []
        
        for det in detections:
            bbox = det['bbox']
            matched = False
            
            for track_id, track in list(self.tracks.items()):
                if self._iou(bbox, track['bbox']) > 0.3:
                    self.tracks[track_id]['bbox'] = bbox
                    self.tracks[track_id]['age'] = 0
                    
                    tracked.append({
                        'track_id': track_id,
                        'bbox': bbox,
                        'conf': det['conf']
                    })
                    matched = True
                    break
            
            if not matched:
                track_id = self.next_id
                self.next_id += 1
                
                self.tracks[track_id] = {
                    'bbox': bbox,
                    'age': 0
                }
                
                tracked.append({
                    'track_id': track_id,
                    'bbox': bbox,
                    'conf': det['conf']
                })
        
        self._remove_old_tracks()
        return tracked
    
    def _iou(self, box1, box2):
        """IOU calculation"""
        x1_1, y1_1, x2_1, y2_1 = box1
        x1_2, y1_2, x2_2, y2_2 = box2
        
        xi1 = max(x1_1, x1_2)
        yi1 = max(y1_1, y1_2)
        xi2 = min(x2_1, x2_2)
        yi2 = min(y2_1, y2_2)
        
        inter = max(0, xi2 - xi1) * max(0, yi2 - yi1)
        union = ((x2_1-x1_1)*(y2_1-y1_1) + 
                (x2_2-x1_2)*(y2_2-y1_2) - inter)
        
        return inter / union if union > 0 else 0
    
    def _remove_old_tracks(self):
        """Remove old tracks"""
        for tid in list(self.tracks.keys()):
            self.tracks[tid]['age'] += 1
            if self.tracks[tid]['age'] > self.max_age:
                del self.tracks[tid]