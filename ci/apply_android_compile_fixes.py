#!/usr/bin/env python3
"""Apply narrowly-scoped Kotlin build fixes to the embedded VANTABLACK source."""

from pathlib import Path
import sys

project = Path(sys.argv[1]).resolve()
native = project / "android-native/src/main/kotlin/com/vantablack/nativeengine"
ocr_file = native / "K3MlKitOcr.kt"
bridge_file = native / "VantablackNativeOcrBridge.kt"


def replace_exact(path: Path, old: str, new: str, expected: int = 1) -> None:
    source = path.read_text(encoding="utf-8")
    count = source.count(old)
    if count != expected:
        raise SystemExit(
            f"Refusing an unsafe patch: {path.name} expected {expected} match(es), found {count}"
        )
    path.write_text(source.replace(old, new), encoding="utf-8")


replace_exact(
    ocr_file,
    'mode.lowercase().takeIf { it in OCR_MODES } ?: "accurate"',
    'mode.lowercase().takeIf { it == "accurate" || it == "balanced" || it == "fast" } ?: "accurate"',
)

replace_exact(
    bridge_file,
    "areModulesAvailable(arrayOf(engine.optionalModuleApi))",
    "areModulesAvailable(engine.optionalModuleApi)",
    expected=3,
)

old_block = """    private fun decodeImagePairBytes(imageBytes: ByteArray, maskBytes: ByteArray): InpaintDecoded =
        decodeImagePairBytes(imageBytes, 0, imageBytes.size, maskBytes, 0, maskBytes.size)

    private fun decodeImagePairBytes(
        frameBytes: ByteArray,
        imageOffset: Int,
        imageLength: Int,
        maskOffset: Int,
        maskLength: Int
    ): InpaintDecoded {"""
new_block = """    private fun decodeImagePairBytes(imageBytes: ByteArray, maskBytes: ByteArray): InpaintDecoded =
        decodeImagePairBytes(imageBytes, 0, imageBytes.size, maskBytes, 0, maskBytes.size)

    private fun decodeImagePairBytes(
        frameBytes: ByteArray,
        imageOffset: Int,
        imageLength: Int,
        maskOffset: Int,
        maskLength: Int
    ): InpaintDecoded =
        decodeImagePairBytes(frameBytes, imageOffset, imageLength, frameBytes, maskOffset, maskLength)

    private fun decodeImagePairBytes(
        imageBytes: ByteArray,
        imageOffset: Int,
        imageLength: Int,
        maskBytes: ByteArray,
        maskOffset: Int,
        maskLength: Int
    ): InpaintDecoded {"""
replace_exact(bridge_file, old_block, new_block)

replace_exact(
    bridge_file,
    "imageOffset.toLong() + imageLength <= frameBytes.size.toLong()",
    "imageOffset.toLong() + imageLength <= imageBytes.size.toLong()",
)
replace_exact(
    bridge_file,
    "maskOffset.toLong() + maskLength <= frameBytes.size.toLong()",
    "maskOffset.toLong() + maskLength <= maskBytes.size.toLong()",
)
replace_exact(
    bridge_file,
    "BitmapFactory.decodeByteArray(frameBytes, imageOffset, imageLength, bounds)",
    "BitmapFactory.decodeByteArray(imageBytes, imageOffset, imageLength, bounds)",
)
replace_exact(
    bridge_file,
    "BitmapFactory.decodeByteArray(frameBytes, maskOffset, maskLength, maskBounds)",
    "BitmapFactory.decodeByteArray(maskBytes, maskOffset, maskLength, maskBounds)",
)
replace_exact(
    bridge_file,
    "BitmapFactory.decodeByteArray(frameBytes, imageOffset, imageLength, options)",
    "BitmapFactory.decodeByteArray(imageBytes, imageOffset, imageLength, options)",
)
replace_exact(
    bridge_file,
    "BitmapFactory.decodeByteArray(frameBytes, maskOffset, maskLength, options)",
    "BitmapFactory.decodeByteArray(maskBytes, maskOffset, maskLength, options)",
)

print("Applied 5 verified Android Kotlin compile fixes to the extracted VANTABLACK source.")
