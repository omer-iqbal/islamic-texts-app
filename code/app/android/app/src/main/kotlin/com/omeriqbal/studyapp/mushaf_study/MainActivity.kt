package com.omeriqbal.studyapp.mushaf_study

import android.app.Activity
import android.content.Intent
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel
import java.io.File

// One channel, "mushaf_study/files": pickFile opens the system file picker (any file, e.g. a
// study backup in Downloads), copies the chosen file into the app's cache and returns that
// copy's path, or null if nothing was picked. After a reinstall the app may read a file in
// Downloads only this way.
class MainActivity : FlutterActivity() {
    private var pending: MethodChannel.Result? = null

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "mushaf_study/files").setMethodCallHandler { call, result ->
            if (call.method != "pickFile") {
                result.notImplemented()
            } else if (pending != null) {
                result.error("busy", "a file is already being picked", null)
            } else {
                pending = result
                val intent = Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
                    addCategory(Intent.CATEGORY_OPENABLE)
                    type = "*/*"
                }
                startActivityForResult(intent, PICK_FILE)
            }
        }
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != PICK_FILE) return
        val result = pending ?: return
        pending = null
        val uri = data?.data
        if (resultCode != Activity.RESULT_OK || uri == null) {
            result.success(null)
            return
        }
        try {
            val out = File(cacheDir, "picked.sqlite")
            contentResolver.openInputStream(uri).use { input ->
                out.outputStream().use { output -> input!!.copyTo(output) }
            }
            result.success(out.path)
        } catch (e: Exception) {
            result.error("copy", e.toString(), null)
        }
    }

    companion object {
        private const val PICK_FILE = 4201
    }
}
