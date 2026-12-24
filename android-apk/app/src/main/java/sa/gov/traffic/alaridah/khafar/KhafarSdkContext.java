package sa.gov.traffic.alaridah.khafar;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.ContextWrapper;
import android.content.Intent;
import android.content.IntentFilter;
import android.os.Build;
import android.os.Handler;

/**
 * سياق تطبيق ثابت لمكتبات SecuGen/Alcor.
 * لا يرتبط بنافذة MainActivity القابلة للتدمير، ويضيف RECEIVER_NOT_EXPORTED
 * لنداءات registerReceiver الداخلية في AlCamera.jar على أندرويد 13 فما فوق.
 */
final class KhafarSdkContext extends ContextWrapper {
    KhafarSdkContext(Context base) {
        super(base.getApplicationContext());
    }

    @Override
    public Context getApplicationContext() {
        return this;
    }

    @Override
    public Intent registerReceiver(BroadcastReceiver receiver, IntentFilter filter) {
        if (Build.VERSION.SDK_INT >= 33) {
            return super.registerReceiver(receiver, filter, Context.RECEIVER_NOT_EXPORTED);
        }
        return super.registerReceiver(receiver, filter);
    }

    @Override
    public Intent registerReceiver(
            BroadcastReceiver receiver,
            IntentFilter filter,
            String broadcastPermission,
            Handler scheduler
    ) {
        if (Build.VERSION.SDK_INT >= 33) {
            return super.registerReceiver(
                    receiver,
                    filter,
                    broadcastPermission,
                    scheduler,
                    Context.RECEIVER_NOT_EXPORTED
            );
        }
        return super.registerReceiver(receiver, filter, broadcastPermission, scheduler);
    }
}
