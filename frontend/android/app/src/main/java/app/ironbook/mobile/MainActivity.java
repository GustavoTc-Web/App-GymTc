package app.ironbook.mobile;

import android.webkit.CookieManager;

import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
    @Override
    public void onStop() {
        super.onStop();
        // Persiste o cookie de sessão antes que o Android encerre o processo em segundo plano.
        CookieManager.getInstance().flush();
    }
}
