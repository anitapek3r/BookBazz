# Changing a photo's background

`u2netp.onnx` is the small U²-Net model (Xuebin Qin and others, https://github.com/xuebinqin/U-2-Net, Apache License 2.0),
in the form published by rembg. MD5 `8e83ca70e441ab06c318d82300c84806`. It runs in the reader's browser with
`onnxruntime-web` (MIT), so no outside service gets the photo. About 8 MB is downloaded, only on first use.

`pictures/` = the owner's four backgrounds, cropped to 3:4 (1200 x 1600) + a small one for the buttons.
