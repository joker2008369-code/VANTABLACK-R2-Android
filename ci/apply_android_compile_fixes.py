#!/usr/bin/env python3
"""Apply narrowly-scoped Kotlin build fixes to the embedded VANTABLACK source."""

from pathlib import Path
import re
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

# Public API types from AndroidX WebKit appear in VantablackNativeOcrBridge's
# public supertypes, so downstream Android modules must receive this dependency.
native_gradle = project / "android-native/build.gradle.kts"
replace_exact(
    native_gradle,
    'implementation("androidx.webkit:webkit:1.12.1")',
    'api("androidx.webkit:webkit:1.12.1")',
)

# Enable BuildConfig generation explicitly for the app module (AGP 8+).
app_gradle = project / "android-app/build.gradle.kts"
app_source = app_gradle.read_text(encoding="utf-8")
if "buildConfig = true" not in app_source:
    app_source, count = re.subn(
        r"(android\s*\{\s*\n)",
        r"\1    buildFeatures {\n        buildConfig = true\n    }\n\n",
        app_source,
        count=1,
    )
    if count != 1:
        raise SystemExit("Could not safely enable BuildConfig in android-app/build.gradle.kts")
    app_gradle.write_text(app_source, encoding="utf-8")

print("Applied verified Kotlin, WebKit API exposure, and BuildConfig fixes to the extracted VANTABLACK source.")
