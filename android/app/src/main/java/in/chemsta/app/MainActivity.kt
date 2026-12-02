package `in`.chemsta.app

import android.annotation.SuppressLint
import android.content.ActivityNotFoundException
import android.content.Intent
import android.content.pm.ActivityInfo
import android.graphics.Color
import android.os.Build
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.webkit.JavascriptInterface
import android.webkit.RenderProcessGoneDetail
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.FrameLayout
import androidx.activity.OnBackPressedCallback
import androidx.appcompat.app.AppCompatActivity
import androidx.core.view.ViewCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat

private const val HOME_PREFIX = "file:///android_asset/www/"
private const val LIGHT_GROUND = "#E9EDF1"
private const val DARK_GROUND = "#0E1317"
private const val LIGHT_SURFACE = "#FFFFFF"   // tab bar colour (--surface in app.css)
private const val DARK_SURFACE = "#161C21"

class MainActivity : AppCompatActivity() {
    private lateinit var root: FrameLayout
    private lateinit var web: WebView
    private lateinit var navStrip: View          // fills the area behind the system navigation bar
    private var dark = false
    private var tabs = true
    private var fullView: View? = null          // a video playing full screen
    private var fullCallback: WebChromeClient.CustomViewCallback? = null

    @Suppress("DEPRECATION")
    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // Draw edge to edge on every Android version (Android 15+ enforces it for apps targeting API 35+),
        // then pad the page so nothing sits under the status bar, navigation bar, notch or keyboard.
        WindowCompat.setDecorFitsSystemWindows(window, false)
        if (Build.VERSION.SDK_INT < 35) {
            window.statusBarColor = Color.TRANSPARENT
            window.navigationBarColor = Color.TRANSPARENT
        }

        root = FrameLayout(this)
        web = WebView(this)
        root.addView(web, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
        navStrip = View(this)
        setContentView(root)
        ViewCompat.setOnApplyWindowInsetsListener(root) { v, insets ->
            val bars = insets.getInsets(WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout())
            val ime = insets.getInsets(WindowInsetsCompat.Type.ime())
            v.setPadding(bars.left, bars.top, bars.right, maxOf(bars.bottom, ime.bottom))
            // The strip sits in the bottom padding, under the navigation bar, so it matches the tab bar above it.
            if (navStrip.parent == null) (window.decorView as ViewGroup).addView(navStrip)
            navStrip.layoutParams = FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, bars.bottom, Gravity.BOTTOM)
            navStrip.visibility = if (ime.bottom > bars.bottom) View.GONE else View.VISIBLE
            WindowInsetsCompat.CONSUMED
        }
        paintBars()

        web.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true          // progress, bookmarks and settings live in localStorage
            // Bundled assets (file:///android_asset) stay readable with every file switch off.
            allowFileAccess = false
            allowContentAccess = false
            allowFileAccessFromFileURLs = false
            allowUniversalAccessFromFileURLs = false
            setSupportMultipleWindows(false)
            javaScriptCanOpenWindowsAutomatically = false
            mediaPlaybackRequiresUserGesture = true
            builtInZoomControls = false
            textZoom = 100
        }
        web.addJavascriptInterface(Bridge(), "Android")
        web.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                val u = request.url
                // Only the app's own pages load inside the app.
                if (u.toString().startsWith(HOME_PREFIX)) return false
                // Web links open in the user's browser; every other scheme (intent:, content:, file: outside assets…) is refused.
                if ((u.scheme == "http" || u.scheme == "https") && request.isForMainFrame && request.hasGesture()) {
                    try { startActivity(Intent(Intent.ACTION_VIEW, u).addCategory(Intent.CATEGORY_BROWSABLE)) } catch (e: ActivityNotFoundException) {}
                }
                return true
            }
            override fun onRenderProcessGone(view: WebView, detail: RenderProcessGoneDetail): Boolean {
                // If the page renderer crashes, rebuild the screen instead of closing the app.
                (view.parent as? ViewGroup)?.removeView(view)
                view.destroy()
                recreate(); return true
            }
        }
        web.webChromeClient = object : WebChromeClient() {
            // Full-screen video: show the player over everything, in landscape, with the system bars hidden.
            override fun onShowCustomView(view: View, callback: CustomViewCallback) {
                if (fullView != null) { callback.onCustomViewHidden(); return }
                fullView = view; fullCallback = callback
                view.setBackgroundColor(Color.BLACK)
                (window.decorView as ViewGroup).addView(view, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
                requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE
                WindowCompat.getInsetsController(window, window.decorView).apply {
                    hide(WindowInsetsCompat.Type.systemBars())
                    systemBarsBehavior = WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
                }
            }
            override fun onHideCustomView() { leaveFullScreen() }
        }
        if (savedInstanceState != null) web.restoreState(savedInstanceState)
        else web.loadUrl(HOME_PREFIX + "index.html")

        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                if (fullView != null) { leaveFullScreen(); return }
                web.evaluateJavascript("(window.APP && APP.back) ? APP.back() : false") { r ->
                    if (r != "true") { isEnabled = false; onBackPressedDispatcher.onBackPressed(); isEnabled = true }
                }
            }
        })
    }

    private fun leaveFullScreen() {
        val v = fullView ?: return
        (window.decorView as ViewGroup).removeView(v)
        fullView = null
        fullCallback?.onCustomViewHidden(); fullCallback = null
        requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED
        WindowCompat.getInsetsController(window, window.decorView).show(WindowInsetsCompat.Type.systemBars())
        paintBars()
    }

    override fun onPause() { super.onPause(); web.onPause() }       // pauses a playing video
    override fun onResume() { super.onResume(); web.onResume() }

    override fun onDestroy() {
        web.stopLoading()
        super.onDestroy()
    }

    override fun onSaveInstanceState(outState: Bundle) { super.onSaveInstanceState(outState); web.saveState(outState) }

    /** Colours the areas behind the status and navigation bars and picks dark or light bar icons. */
    private fun paintBars() {
        val ground = Color.parseColor(if (dark) DARK_GROUND else LIGHT_GROUND)
        val surface = Color.parseColor(if (dark) DARK_SURFACE else LIGHT_SURFACE)
        root.setBackgroundColor(ground)
        web.setBackgroundColor(ground)
        navStrip.setBackgroundColor(if (tabs) surface else ground)
        WindowCompat.getInsetsController(window, window.decorView).apply {
            isAppearanceLightStatusBars = !dark
            isAppearanceLightNavigationBars = !dark
        }
    }

    inner class Bridge {
        @JavascriptInterface
        fun setDark(d: Boolean) { runOnUiThread { dark = d; paintBars() } }

        /** true when the page shows its bottom tab bar (false while reading a topic or doing a quiz). */
        @JavascriptInterface
        fun setTabs(t: Boolean) { runOnUiThread { tabs = t; paintBars() } }
    }
}
