import os
import cv2
import numpy as np
import tensorrt as trt
import pycuda.driver as cuda
import threading


class TRTDetector:
    """
    TensorRT YOLOv8 Detector
    - Thread-safe CUDA initialization
    - Works with multiple cameras
    - Compatible with TensorRT 10+
    """
    
    # Class-level lock and context management
    _cuda_initialized = False
    _init_lock = threading.Lock()
    _infer_lock = threading.Lock()  # 🔥 NEW: Inference lock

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
        # INITIALIZE CUDA (Thread-safe, ONE TIME ONLY)
        # --------------------------------------------------
        with TRTDetector._init_lock:
            if not TRTDetector._cuda_initialized:
                try:
                    cuda.init()
                    TRTDetector._cuda_initialized = True
                    print("[TRTDetector] ✅ CUDA initialized")
                except Exception as e:
                    print(f"[TRTDetector] ⚠️ CUDA init error: {e}")

        # Create device and primary context
        self.device = cuda.Device(0)
        self.cuda_context = self.device.retain_primary_context()
        self.cuda_context.push()

        try:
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
            # BINDINGS (TensorRT 10+ Compatible)
            # --------------------------------------------------
            self.inputs = []
            self.outputs = []
            self.bindings = []

            # Check TensorRT version and use appropriate API
            trt_version = int(trt.__version__.split('.')[0])
            
            if trt_version >= 10:
                # TensorRT 10+ API
                num_io_tensors = self.engine.num_io_tensors
                
                for i in range(num_io_tensors):
                    tensor_name = self.engine.get_tensor_name(i)
                    
                    # Get shape
                    shape = self.engine.get_tensor_shape(tensor_name)
                    
                    # Handle dynamic batch
                    if shape[0] == -1:
                        shape = (1, *shape[1:])
                        self.context.set_input_shape(tensor_name, shape)

                    size = trt.volume(shape)
                    dtype = trt.nptype(self.engine.get_tensor_dtype(tensor_name))

                    # Allocate memory
                    host_mem = cuda.pagelocked_empty(size, dtype)
                    device_mem = cuda.mem_alloc(host_mem.nbytes)

                    # Check if input or output
                    if self.engine.get_tensor_mode(tensor_name) == trt.TensorIOMode.INPUT:
                        self.input_h = shape[-2]
                        self.input_w = shape[-1]
                        self.inputs.append((host_mem, device_mem, tensor_name))
                    else:
                        self.outputs.append((host_mem, device_mem, tensor_name))
            else:
                # TensorRT 8/9 API (legacy)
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

            self.trt_version = trt_version
            print(f"[TRTDetector] ✅ Engine ready | TensorRT v{trt_version} | Input: {self.input_w}x{self.input_h}")

        finally:
            # Pop context after initialization
            self.cuda_context.pop()

    # --------------------------------------------------
    # INFERENCE (THREAD-SAFE with LOCK)
    # --------------------------------------------------
    def infer(self, frame):
        # 🔥 CRITICAL: Lock the entire inference operation
        with TRTDetector._infer_lock:
            # Push context for this thread
            self.cuda_context.push()

            try:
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

                # EXECUTE - version dependent
                if self.trt_version >= 10:
                    # TensorRT 10+ execution
                    for inp in self.inputs:
                        self.context.set_tensor_address(inp[2], int(inp[1]))
                    
                    for out in self.outputs:
                        self.context.set_tensor_address(out[2], int(out[1]))
                    
                    self.context.execute_async_v3(stream_handle=self.stream.handle)
                else:
                    # TensorRT 8/9 execution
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
            
            finally:
                # ALWAYS pop context after inference
                self.cuda_context.pop()

    def cleanup(self):
        """Explicit cleanup method"""
        try:
            if hasattr(self, 'cuda_context') and self.cuda_context:
                self.cuda_context.push()
                # Free device memory
                for inp in self.inputs:
                    if len(inp) > 1:
                        inp[1].free()
                for out in self.outputs:
                    if len(out) > 1:
                        out[1].free()
                self.cuda_context.pop()
                self.cuda_context.detach()
                print("[TRTDetector] ✅ Cleaned up CUDA context")
        except Exception as e:
            print(f"[TRTDetector] ⚠️ Cleanup warning: {e}")

    def __del__(self):
        """Cleanup CUDA context on deletion"""
        self.cleanup()