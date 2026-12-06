package app.yearnly.android;

import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebView;
import androidx.activity.EdgeToEdge;
import androidx.activity.OnBackPressedCallback;
import androidx.activity.SystemBarStyle;
import com.getcapacitor.BridgeActivity;
import com.getcapacitor.BridgeWebViewClient;
import java.util.Map;

public class MainActivity extends BridgeActivity {

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        if (bridge == null) {
            return;
        }

        // Light icons on the black page, on every Android version.
        SystemBarStyle dark = SystemBarStyle.dark(Color.TRANSPARENT);
        EdgeToEdge.enable(this, dark, dark);

        // Back goes back a page. On the first page and on the offline page, it leaves the app.
        OnBackPressedCallback back = new OnBackPressedCallback(false) {
            @Override
            public void handleOnBackPressed() {
                bridge.getWebView().goBack();
            }
        };
        getOnBackPressedDispatcher().addCallback(this, back);
        String offlineUrl = bridge.getErrorUrl();

        bridge.setWebViewClient(
            new BridgeWebViewClient(bridge) {
                @Override
                public void onReceivedHttpError(WebView view, WebResourceRequest request, WebResourceResponse errorResponse) {
                    // Capacitor swaps every main-frame 4xx and 5xx for the offline page. Only an outage gets it;
                    // the site's own error pages show as sent, and plugins still hear about every error.
                    super.onReceivedHttpError(view, isOutage(errorResponse) ? request : new SubframeRequest(request), errorResponse);
                }

                @Override
                public void doUpdateVisitedHistory(WebView view, String url, boolean isReload) {
                    super.doUpdateVisitedHistory(view, url, isReload);
                    // Back from the offline page would retry the failed page and land here again.
                    back.setEnabled(view.canGoBack() && !url.equals(offlineUrl));
                }
            }
        );
    }

    // A 502, 503, or 504 from the host rather than the site. The site sends its Content-Security-Policy on every
    // response (app/security.py), including its own 503 when photo storage fails.
    private static boolean isOutage(WebResourceResponse response) {
        int status = response.getStatusCode();
        if (status != 502 && status != 503 && status != 504) {
            return false;
        }
        Map<String, String> headers = response.getResponseHeaders();
        if (headers != null) {
            for (String name : headers.keySet()) {
                if ("Content-Security-Policy".equalsIgnoreCase(name)) {
                    return false;
                }
            }
        }
        return true;
    }

    // The same request, reported as not the main frame, so Capacitor notifies its plugins and skips the swap.
    // (Bridge.getWebViewListeners() is package-private, so the shell can't notify them itself.)
    private static final class SubframeRequest implements WebResourceRequest {

        private final WebResourceRequest request;

        SubframeRequest(WebResourceRequest request) {
            this.request = request;
        }

        @Override
        public Uri getUrl() {
            return request.getUrl();
        }

        @Override
        public boolean isForMainFrame() {
            return false;
        }

        @Override
        public boolean isRedirect() {
            return request.isRedirect();
        }

        @Override
        public boolean hasGesture() {
            return request.hasGesture();
        }

        @Override
        public String getMethod() {
            return request.getMethod();
        }

        @Override
        public Map<String, String> getRequestHeaders() {
            return request.getRequestHeaders();
        }
    }
}
