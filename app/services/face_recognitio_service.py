import face_recognition
import numpy as np
from typing import List, Optional

class FaceRecognitionService:
    def __init__(self, tolerance=0.6):
        self.tolerance = tolerance
    
    def encode_face(self, image_path: str) -> Optional[List[float]]:
        try:
            image = face_recognition.load_image_file(image_path)
            encodings = face_recognition.face_encodings(image)
            if encodings:
                return encodings[0].tolist()
            return None
        except Exception as e:
            return None
    
    def compare_faces(self, known_encoding: List[float], unknown_encoding: List[float]) -> bool:
        known = np.array(known_encoding)
        unknown = np.array(unknown_encoding)
        distance = face_recognition.face_distance([known], unknown)[0]
        return distance <= self.tolerance
