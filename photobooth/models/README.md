# GTA photo matching models

The booth loads these unmodified ONNX files locally with OpenCV DNN.

- [YuNet](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet)
  detects faces using `face_detection_yunet_2023mar.onnx`. See [MIT license](LICENSE-YuNet).
- [TinyLens gender-classifier-small](https://huggingface.co/tinylens/gender-classifier-small)
  supplies `onnx/model.onnx` as `tinylens-gender-small.onnx`. See [Apache 2.0 license](LICENSE-TinyLens).
  The model estimates perceived binary gender from a face crop and can guess
  incorrectly. It uses MobileNetV4 (timm / Google) and was trained on
  [FairFace](https://github.com/joojs/fairface) by Kärkkäinen and Joo (CC BY 4.0).

## Frames virtual backgrounds

`selfie-landscape.onnx` is the [ONNX Community conversion of MediaPipe Selfie Segmentation Landscape](https://huggingface.co/onnx-community/mediapipe_selfie_segmentation_landscape) from `onnx/model.onnx`, distributed under [Apache 2.0](LICENSE-TinyLens). OpenCV DNN runs locally on RGB images scaled to 256 × 144. The switch is hidden when the model cannot load.
