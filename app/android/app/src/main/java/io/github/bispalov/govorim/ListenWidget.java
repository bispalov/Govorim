package io.github.bispalov.govorim;

import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.widget.RemoteViews;

/** Віджет головного екрана: одна велика кнопка «Слухати», натискання відкриває вікно ListenActivity. */
public class ListenWidget extends AppWidgetProvider {

    @Override
    public void onUpdate(Context c, AppWidgetManager m, int[] ids) {
        RemoteViews v = views(c);
        for (int id : ids) m.updateAppWidget(id, v);
    }

    /** Мова меню змінилась — оновити підпис на всіх віджетах. */
    static void refresh(Context c) {
        AppWidgetManager m = AppWidgetManager.getInstance(c);
        if (m == null) return;   // пристрій без віджетів
        ComponentName me = new ComponentName(c, ListenWidget.class);
        if (m.getAppWidgetIds(me).length > 0) m.updateAppWidget(me, views(c));
    }

    private static RemoteViews views(Context c) {
        QuickConf q = QuickConf.load(c);
        RemoteViews v = new RemoteViews(c.getPackageName(), R.layout.widget_listen);
        v.setTextViewText(R.id.wl_text, q.t("Слухати", "Слушать", "Listen"));
        v.setContentDescription(R.id.wl_root, q.t("Слухати й показати текст", "Слушать и показать текст", "Listen and show the text"));
        v.setOnClickPendingIntent(R.id.wl_root, PendingIntent.getActivity(c, 1, ListenActivity.intent(c),
            PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE));
        return v;
    }
}
