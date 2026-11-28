package com.jarvis.companion;

import android.animation.ValueAnimator;
import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.os.Build;
import android.os.SystemClock;
import android.util.AttributeSet;
import android.view.View;

public final class VoiceWaveform extends View {
    static final int IDLE = 0, LISTENING = 1, SPEAKING = 2;

    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private int state;
    private float level;

    public VoiceWaveform(Context context, AttributeSet attrs) {
        super(context, attrs);
        paint.setStrokeCap(Paint.Cap.ROUND);
    }

    void showState(int next) {
        state = next;
        level = 0;
        invalidate();
    }

    void updateLevel(float rms) {
        level = Math.max(0, Math.min(1, (rms + 1) / 12f));
        invalidate();
    }

    @Override protected void onDraw(Canvas canvas) {
        super.onDraw(canvas);
        float step = getWidth() / 27f;
        float center = getHeight() / 2f;
        paint.setStrokeWidth(Math.max(2, step * .24f));
        paint.setColor(state == IDLE ? 0xff7895a5 : 0xff9fe8dc);
        boolean animate = state != IDLE && (Build.VERSION.SDK_INT < 26 || ValueAnimator.areAnimatorsEnabled());
        double phase = animate ? SystemClock.uptimeMillis() * .008 : 0;
        for (int i = 1; i <= 26; i++) {
            double shape = Math.sin(Math.PI * i / 27);
            double motion = .35 + .65 * Math.abs(Math.sin(i * .54 + phase));
            double amplitude = state == SPEAKING ? .65 : state == LISTENING ? .12 + level * .72 : 0;
            float half = (float) (2 + center * amplitude * shape * motion);
            canvas.drawLine(i * step, center - half, i * step, center + half, paint);
        }
        if (animate && isShown()) postInvalidateOnAnimation();
    }
}
