package app.yearnly.android;

import android.content.Intent;
import android.content.res.ColorStateList;
import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.RippleDrawable;
import android.os.Bundle;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.TextView;
import androidx.activity.EdgeToEdge;
import androidx.activity.SystemBarStyle;
import androidx.appcompat.app.AppCompatActivity;
import androidx.core.content.ContextCompat;
import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowInsetsCompat;
import androidx.lifecycle.Lifecycle;
import com.google.android.play.agesignals.AgeSignalsManagerFactory;

/**
 * The app's first screen. It runs the age check (AgeCheck, ADR 0024) and opens the site's MainActivity only when the
 * check allows it. MainActivity isn't exported, so no other app can skip this. Black with white text and a white
 * outline Try again, like the offline page and the iOS check.
 */
public class AgeCheckActivity extends AppCompatActivity {

    private AgeCheck check;
    private ProgressBar spinner;
    private TextView message;
    private Button tryAgain;
    // A result that came in while the app was away, held until it's back.
    private AgeCheck.Result pending;
    // Most launches pass well within a second, so the spinner waits a moment before it shows.
    private final Runnable showSpinner = () -> spinner.setVisibility(View.VISIBLE);

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        // The manifest's launch theme draws the plain black launch screen. This one draws the check itself.
        setTheme(R.style.AppTheme_NoActionBar);
        super.onCreate(savedInstanceState);
        // Opened from the Play Store, then from the home screen, Android can stack a second check on this task.
        // Whatever is below already came through a check, so show it instead.
        Intent launch = getIntent();
        if (!isTaskRoot() && Intent.ACTION_MAIN.equals(launch.getAction()) && launch.hasCategory(Intent.CATEGORY_LAUNCHER)) {
            finish();
            return;
        }
        SystemBarStyle dark = SystemBarStyle.dark(Color.TRANSPARENT);
        EdgeToEdge.enable(this, dark, dark);

        spinner = new ProgressBar(this);
        spinner.setIndeterminateTintList(ColorStateList.valueOf(Color.WHITE));
        spinner.setContentDescription(getString(R.string.age_check_checking));

        message = new TextView(this);
        message.setTextColor(Color.WHITE);
        message.setTextSize(TypedValue.COMPLEX_UNIT_SP, 17);
        message.setLineSpacing(0, 1.25f);
        message.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);

        tryAgain = new Button(this);
        tryAgain.setText(R.string.age_check_try_again);
        tryAgain.setAllCaps(false);
        tryAgain.setTextColor(Color.WHITE);
        tryAgain.setTextSize(TypedValue.COMPLEX_UNIT_SP, 17);
        tryAgain.setStateListAnimator(null);
        tryAgain.setMinHeight(dp(48));
        tryAgain.setMinimumHeight(dp(48));
        tryAgain.setPadding(dp(24), 0, dp(24), 0);
        GradientDrawable outline = new GradientDrawable();
        outline.setCornerRadius(dp(24));
        outline.setStroke(dp(1), Color.WHITE);
        tryAgain.setBackground(new RippleDrawable(ColorStateList.valueOf(0x33FFFFFF), outline, null));
        tryAgain.setOnClickListener(view -> run());

        LinearLayout column = new LinearLayout(this);
        column.setOrientation(LinearLayout.VERTICAL);
        column.setGravity(Gravity.CENTER_VERTICAL | Gravity.START);
        column.setPadding(dp(24), dp(24), dp(24), dp(24));
        column.addView(spinner, wrap(0));
        column.addView(message, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        column.addView(tryAgain, wrap(dp(16)));

        // Centered when it fits. At the largest text sizes it scrolls, so Try again stays reachable.
        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        scroll.addView(column, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        ViewCompat.setOnApplyWindowInsetsListener(scroll, (view, insets) -> {
            Insets bars = insets.getInsets(WindowInsetsCompat.Type.systemBars() | WindowInsetsCompat.Type.displayCutout());
            view.setPadding(bars.left, bars.top, bars.right, bars.bottom);
            return WindowInsetsCompat.CONSUMED;
        });
        setContentView(scroll);

        check = new AgeCheck(AgeSignalsManagerFactory.create(getApplicationContext()), ContextCompat.getMainExecutor(this));
        run();
    }

    private void run() {
        show(null);
        spinner.postDelayed(showSpinner, 400);
        check.run(this, this::finished);
    }

    private void finished(AgeCheck.Result result) {
        spinner.removeCallbacks(showSpinner);
        if (isFinishing() || isDestroyed()) {
            return;
        }
        // Android won't open an activity for an app in the background, so a result waits until the app is back.
        if (!getLifecycle().getCurrentState().isAtLeast(Lifecycle.State.RESUMED)) {
            pending = result;
            return;
        }
        apply(result);
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (pending != null) {
            AgeCheck.Result result = pending;
            pending = null;
            apply(result);
        }
    }

    private void apply(AgeCheck.Result result) {
        if (result == AgeCheck.Result.OPEN) {
            // The app has no deep links. If it gets some, pass the launch intent's data on here.
            startActivity(new Intent(this, MainActivity.class));
            finish();
            return;
        }
        show(result);
    }

    // While checking (null), only the spinner, after a moment. Under 18 gets no Try again: the answer won't change.
    private void show(AgeCheck.Result result) {
        spinner.setVisibility(result == null ? View.INVISIBLE : View.GONE);
        message.setVisibility(result == null ? View.GONE : View.VISIBLE);
        tryAgain.setVisibility(result == null || result == AgeCheck.Result.UNDERAGE ? View.GONE : View.VISIBLE);
        if (result == AgeCheck.Result.UNDERAGE) {
            message.setText(R.string.age_check_underage);
        } else if (result == AgeCheck.Result.VERIFY_IN_PLAY) {
            message.setText(R.string.age_check_verify);
        } else if (result == AgeCheck.Result.UNCONFIRMED) {
            message.setText(R.string.age_check_unconfirmed);
        }
    }

    private LinearLayout.LayoutParams wrap(int topMargin) {
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT,
            ViewGroup.LayoutParams.WRAP_CONTENT
        );
        params.topMargin = topMargin;
        return params;
    }

    private int dp(int value) {
        return Math.round(TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, value, getResources().getDisplayMetrics()));
    }
}
