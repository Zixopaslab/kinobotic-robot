#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../02_Dashboard"
base=https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models
fetch() {
    if [ ! -e "$1" ]; then
        curl -fLsS --retry 2 "$base/$2" -o "$1.part"
        echo "$3  $1.part" | sha256sum --check -
        mv "$1.part" "$1"
    fi
    echo "$3  $1" | sha256sum --check -
}
fetch face.onnx face_detection_yunet/face_detection_yunet_2023mar.onnx 8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4
fetch objects.onnx object_detection_nanodet/object_detection_nanodet_2022nov.onnx 4b82da9944b88577175ee23a459dce2e26e6e4be573def65b1055dc2d9720186
