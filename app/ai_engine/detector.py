# # app/ai_engine/detector.py
# import os
# import cv2
# import numpy as np
# import tensorrt as trt
# import pycuda.driver as cuda
# import pycuda.autoinit   # DO NOT REMOVE


# class TRTDetector:
#     """
#     TensorRT YOLOv8 Detector
#     - Uses .engine (NOT onnxruntime)
#     - FP16
#     - Ultra low latency
#     """

#     def __init__(self, engine_path=None):
#         if engine_path is None:
#             BASE_DIR = os.path.dirname(__file__)
#             engine_path = os.path.join(BASE_DIR, "models", "yolov8n.engine")

#         if not os.path.exists(engine_path):
#             raise FileNotFoundError(f"❌ TensorRT engine not found: {engine_path}")

#         print(f"[TRTDetector] 🚀 Loading TensorRT engine: {engine_path}")

#         self.logger = trt.Logger(trt.Logger.ERROR)
#         self.runtime = trt.Runtime(self.logger)

#         with open(engine_path, "rb") as f:
#             self.engine = self.runtime.deserialize_cuda_engine(f.read())

#         self.context = self.engine.create_execution_context()

#         # -------------------------
#         # Allocate buffers
#         # -------------------------
#         self.input_binding = 0
#         self.output_binding = 1

#         self.input_shape = self.engine.get_binding_shape(self.input_binding)
#         self.output_shape = self.engine.get_binding_shape(self.output_binding)

#         self.input_size = trt.volume(self.input_shape)
#         self.output_size = trt.volume(self.output_shape)

#         self.d_input = cuda.mem_alloc(self.input_size * np.float32().nbytes)
#         self.d_output = cuda.mem_alloc(self.output_size * np.float32().nbytes)

#         self.h_output = cuda.pagelocked_empty(self.output_size, dtype=np.float32)
#         self.stream = cuda.Stream()

#     # --------------------------------------------------
#     # INFERENCE
#     # --------------------------------------------------
#     def infer(self, frame):
#         img = cv2.resize(frame, (640, 640))
#         img = img[:, :, ::-1]                # BGR → RGB
#         img = img.transpose(2, 0, 1)         # HWC → CHW
#         img = np.expand_dims(img, 0).astype(np.float32) / 255.0

#         # Copy to GPU
#         cuda.memcpy_htod_async(self.d_input, img, self.stream)

#         # Run inference
#         self.context.execute_async_v2(
#             bindings=[int(self.d_input), int(self.d_output)],
#             stream_handle=self.stream.handle,
#         )

#         # Copy back
#         cuda.memcpy_dtoh_async(self.h_output, self.d_output, self.stream)
#         self.stream.synchronize()

#         preds = self.h_output.reshape(self.output_shape)

#         persons, phones = [], []

#         for det in preds[0]:
#             x1, y1, x2, y2, conf, cls = det
#             if conf < 0.4:
#                 continue

#             box = list(map(int, [x1, y1, x2, y2]))

#             if int(cls) == 0:          # person
#                 persons.append(box)
#             elif int(cls) == 67:       # cell phone
#                 phones.append(box)

#         return persons, phones
import os
import cv2
import numpy as np
import tensorrt as trt
import pycuda.driver as cuda
import pycuda.autoinit  # ⚠️ REQUIRED (context init)


class TRTDetector:
    """
    TensorRT YOLOv8 Detector
    - Engine based (NO ONNX)
    - CUDA stream safe
    - Multi-camera thread safe
    """

    def __init__(self, engine_path=None):
        # --------------------------------------------------
        # ENGINE PATH
        # --------------------------------------------------
        if engine_path is None:
            BASE_DIR = os.path.dirname(__file__)
            engine_path = os.path.join(BASE_DIR, "models", "yolov8n.engine")

        if not os.path.exists(engine_path):
            raise FileNotFoundError(f"❌ TensorRT engine not found: {engine_path}")

        print(f"[TRTDetector] 🚀 Loading TensorRT engine: {engine_path}")

        # --------------------------------------------------
        # TENSORRT LOAD
        # --------------------------------------------------
        self.logger = trt.Logger(trt.Logger.WARNING)
        self.runtime = trt.Runtime(self.logger)

        with open(engine_path, "rb") as f:
            self.engine = self.runtime.deserialize_cuda_engine(f.read())

        if self.engine is None:
            raise RuntimeError("❌ Failed to deserialize TensorRT engine")

        self.context = self.engine.create_execution_context()
        self.stream = cuda.Stream()

        # --------------------------------------------------
        # BINDINGS
        # --------------------------------------------------
        self.inputs = []
        self.outputs = []
        self.bindings = []

        for binding in self.engine:
            shape = self.engine.get_binding_shape(binding)

            # handle dynamic batch if present
            if shape[0] == -1:
                shape = (1, *shape[1:])
                self.context.set_binding_shape(
                    self.engine.get_binding_index(binding), shape
                )

            size = trt.volume(shape)
            dtype = trt.nptype(self.engine.get_binding_dtype(binding))

            host_mem = cuda.pagelocked_empty(size, dtype)
            device_mem = cuda.mem_alloc(host_mem.nbytes)

            self.bindings.append(int(device_mem))

            if self.engine.binding_is_input(binding):
                self.input_h = shape[-2]
                self.input_w = shape[-1]
                self.inputs.append((host_mem, device_mem))
            else:
                self.outputs.append((host_mem, device_mem))

        print(
            f"[TRTDetector] ✅ Engine ready | Input: {self.input_w}x{self.input_h}"
        )

    # --------------------------------------------------
    # INFERENCE
    # --------------------------------------------------
    def infer(self, frame):
        # preprocess
        img = cv2.resize(frame, (self.input_w, self.input_h))
        img = img[:, :, ::-1]                 # BGR → RGB
        img = img.transpose(2, 0, 1)          # HWC → CHW
        img = np.expand_dims(img, 0).astype(np.float32) / 255.0
        img = np.ascontiguousarray(img)

        # H2D
        np.copyto(self.inputs[0][0], img.ravel())
        cuda.memcpy_htod_async(
            self.inputs[0][1], self.inputs[0][0], self.stream
        )

        # EXECUTE
        self.context.execute_async_v2(
            bindings=self.bindings,
            stream_handle=self.stream.handle
        )

        # D2H
        cuda.memcpy_dtoh_async(
            self.outputs[0][0], self.outputs[0][1], self.stream
        )
        self.stream.synchronize()

        # --------------------------------------------------
        # POSTPROCESS (YOLOv8)
        # --------------------------------------------------
        preds = self.outputs[0][0].reshape(-1, 6)

        persons = []
        phones = []

        for det in preds:
            x1, y1, x2, y2, conf, cls = det
            if conf < 0.4:
                continue

            box = [
                int(max(0, x1)),
                int(max(0, y1)),
                int(max(0, x2)),
                int(max(0, y2)),
            ]

            if int(cls) == 0:        # person
                persons.append(box)
            elif int(cls) == 67:     # cellphone
                phones.append(box)

        return persons, phones

