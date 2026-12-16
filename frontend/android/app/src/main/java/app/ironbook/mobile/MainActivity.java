package app.ironbook.mobile;

import android.os.Bundle;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.CookieManager;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebView;
import android.widget.Button;
import android.widget.TextView;

import com.getcapacitor.BridgeActivity;
import com.getcapacitor.BridgeWebViewClient;

public class MainActivity extends BridgeActivity {
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        if (bridge == null || bridge.getServerUrl() == null) return;

        // A página remota ainda pode estar acordando. Não troque a origem do WebView.
        View startup = getLayoutInflater().inflate(R.layout.startup, null);
        addContentView(startup, new ViewGroup.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        TextView status = startup.findViewById(R.id.connection_status);
        Button retry = startup.findViewById(R.id.retry);
        WebView web = bridge.getWebView();
        web.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS);
        Runnable slow = () -> status.setText(R.string.starting);
        startup.postDelayed(slow, 6000);
        bridge.setWebViewClient(new BridgeWebViewClient(bridge) {
            private boolean failed;

            private void showError(int message) {
                startup.removeCallbacks(slow);
                failed = true;
                status.setText(message);
                retry.setVisibility(View.VISIBLE);
                retry.setOnClickListener(button -> {
                    failed = false;
                    retry.setVisibility(View.GONE);
                    status.setText(R.string.connecting);
                    startup.postDelayed(slow, 6000);
                    web.reload();
                });
            }

            @Override
            public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
                super.onReceivedError(view, request, error);
                if (request.isForMainFrame()) showError(R.string.connection_failed);
            }

            @Override
            public void onReceivedHttpError(WebView view, WebResourceRequest request, WebResourceResponse response) {
                super.onReceivedHttpError(view, request, response);
                if (request.isForMainFrame()) showError(R.string.server_unavailable);
            }

            @Override
            public void onPageFinished(WebView view, String url) {
                super.onPageFinished(view, url);
                if (failed || view.getProgress() != 100) return;
                view.evaluateJavascript("!!document.querySelector('#root > .app, #root > .startup')", ready -> {
                    if (failed) return;
                    if (!"true".equals(ready)) {
                        showError(R.string.server_unavailable);
                        return;
                    }
                    startup.removeCallbacks(slow);
                    web.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_AUTO);
                    ((ViewGroup) startup.getParent()).removeView(startup);
                    // A partir daqui o React trata erros sem recarregar o treino.
                    bridge.setWebViewClient(new BridgeWebViewClient(bridge));
                });
            }
        });
    }

    @Override
    public void onStop() {
        super.onStop();
        // Persiste o cookie de sessão antes que o Android encerre o processo em segundo plano.
        CookieManager.getInstance().flush();
    }
}
