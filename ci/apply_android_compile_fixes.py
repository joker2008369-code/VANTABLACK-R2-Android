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


# Support both the legacy Play-services OCR engine and the bundled multi-script engine.
ocr_source = ocr_file.read_text(encoding="utf-8")
legacy_mode = 'mode.lowercase().takeIf { it in OCR_MODES } ?: "accurate"'
if legacy_mode in ocr_source:
    replace_exact(
        ocr_file,
        legacy_mode,
        'mode.lowercase().takeIf { it == "accurate" || it == "balanced" || it == "fast" } ?: "accurate"',
    )
elif 'val normalizedMode = mode.lowercase().trim()' not in ocr_source:
    raise SystemExit("Unrecognized native OCR mode handling; refusing an unsafe patch")

bridge_source = bridge_file.read_text(encoding="utf-8")
legacy_module_check = "areModulesAvailable(arrayOf(engine.optionalModuleApi))"
module_check_count = bridge_source.count(legacy_module_check)
if module_check_count == 3:
    replace_exact(
        bridge_file,
        legacy_module_check,
        "areModulesAvailable(engine.optionalModuleApi)",
        expected=3,
    )
elif module_check_count == 0 and '.put("bundled", true)' in bridge_source and '.put("scripts", JSONArray(K3MlKitOcr.AVAILABLE_SCRIPTS))' in bridge_source:
    # Bundled ML Kit scripts do not use Google Play-services ModuleInstall.
    pass
elif module_check_count == 0 and '.put("bundled", false)' in bridge_source:
    # Validate the per-script Unbundled/GMS path rather than accepting a loose marker.
    model_manager_file = native / "GoogleMlKitTextModelManager.kt"
    if not model_manager_file.is_file():
        raise SystemExit("Unbundled ML Kit bridge is missing GoogleMlKitTextModelManager.kt")
    manager_source = model_manager_file.read_text(encoding="utf-8")
    required_bridge_markers = (
        "fun checkOcrModel(requestId: String)",
        "fun installOcrModel(requestId: String)",
        "GoogleMlKitTextModelManager.scriptStatus(appContext)",
        "GoogleMlKitTextModelManager.installAllScripts(appContext)",
        '.put("managedBy", "Google Play services")',
        '.put("engine", "google-ml-kit")',
        '.put("bundled", false)',
        '.put("scriptStatus", array)',
        '.put("missingCount", statuses.size - ready)',
    )
    required_manager_markers = (
        "object GoogleMlKitTextModelManager",
        "private fun createRecognizer(script: String): TextRecognizer",
        "TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS)",
        "TextRecognition.getClient(JapaneseTextRecognizerOptions.Builder().build())",
        "TextRecognition.getClient(ChineseTextRecognizerOptions.Builder().build())",
        "TextRecognition.getClient(KoreanTextRecognizerOptions.Builder().build())",
        "TextRecognition.getClient(DevanagariTextRecognizerOptions.Builder().build())",
        "ModuleInstall.getClient(context.applicationContext)",
        "client.areModulesAvailable(recognizer).awaitResult()",
        "ModuleInstallRequest.newBuilder().setListener(listener)",
        "clients.forEach { requestBuilder.addApi(it) }",
        "client.installModules(requestBuilder.build()).awaitResult()",
        "suspend fun scriptStatus(context: Context)",
        "suspend fun installAllScripts(",
        "before.filterNot { it.installed }",
        "ModuleInstallStatusUpdate.InstallState.STATE_COMPLETED",
        "ModuleInstallStatusUpdate.InstallState.STATE_FAILED",
        "ModuleInstallStatusUpdate.InstallState.STATE_CANCELED",
    )
    missing_bridge = [marker for marker in required_bridge_markers if marker not in bridge_source]
    missing_manager = [marker for marker in required_manager_markers if marker not in manager_source]
    if missing_bridge or missing_manager:
        details = []
        if missing_bridge:
            details.append("bridge: " + ", ".join(missing_bridge))
        if missing_manager:
            details.append("manager: " + ", ".join(missing_manager))
        raise SystemExit("Unbundled ML Kit bridge validation failed; missing " + "; ".join(details))
else:
    raise SystemExit("Unrecognized OCR model-install bridge; refusing an unsafe patch")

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

print("Verified the selected OCR model-install path and applied Kotlin, WebKit API exposure, and BuildConfig fixes.")
