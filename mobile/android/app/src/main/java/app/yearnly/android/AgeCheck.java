package app.yearnly.android;

import android.app.Activity;
import com.google.android.play.agesignals.AgeSignalsAccessRequest;
import com.google.android.play.agesignals.AgeSignalsAccessResult;
import com.google.android.play.agesignals.AgeSignalsManager;
import com.google.android.play.agesignals.AgeSignalsRequest;
import com.google.android.play.agesignals.AgeSignalsResult;
import com.google.android.play.agesignals.ApplicableAgeFeaturesRequest;
import com.google.android.play.agesignals.ApplicableAgeFeaturesResult;
import com.google.android.play.agesignals.model.AgeSignalsStatus;
import com.google.android.play.agesignals.model.ApplicableAgeFeature;
import java.util.Set;
import java.util.concurrent.Executor;

/**
 * The age check before the site loads, with Google Play's Age Signals API (ADR 0024, the same rule as iOS). Where a law
 * makes Play share ages, the site opens only for a shared range of 18 or over. Elsewhere the sign-up attestation
 * applies. The range and installId decide this one launch and are dropped: never stored, sent, or logged.
 */
final class AgeCheck {

    enum Result {
        OPEN,
        UNDERAGE,
        VERIFY_IN_PLAY,
        UNCONFIRMED
    }

    interface Callback {
        void done(Result result);
    }

    private final AgeSignalsManager manager;
    private final Executor executor;

    AgeCheck(AgeSignalsManager manager, Executor executor) {
        this.manager = manager;
        this.executor = executor;
    }

    void run(Activity activity, Callback callback) {
        manager
            .getApplicableAgeFeatures(ApplicableAgeFeaturesRequest.builder().build())
            .addOnCompleteListener(executor, features -> {
                // Play says whether a law makes it share ages. When it can't say, the sign-up attestation applies, as
                // it always has, so an error never locks out someone the law doesn't cover.
                if (!features.isSuccessful() || !mandatory(features.getResult())) {
                    callback.done(Result.OPEN);
                    return;
                }
                // The law applies, so the app opens only on a shared range of 18 or over. Play shows any prompt.
                AgeSignalsAccessRequest request = AgeSignalsAccessRequest.builder().setActivity(activity).build();
                manager
                    .requestAgeSignalsAccess(request)
                    .addOnCompleteListener(executor, access -> {
                        Integer status = access.isSuccessful() ? status(access.getResult()) : null;
                        if (status == null || status != AgeSignalsStatus.SHARED) {
                            boolean verify = status != null && status == AgeSignalsStatus.VERIFICATION_REQUIRED;
                            callback.done(verify ? Result.VERIFY_IN_PLAY : Result.UNCONFIRMED);
                            return;
                        }
                        manager
                            .checkAgeSignals(AgeSignalsRequest.builder().build())
                            .addOnCompleteListener(executor, signals -> {
                                AgeSignalsResult range = signals.isSuccessful() ? signals.getResult() : null;
                                callback.done(range == null ? Result.UNCONFIRMED : decide(range));
                            });
                    });
            });
    }

    static boolean mandatory(ApplicableAgeFeaturesResult result) {
        Set<Integer> features = result == null ? null : result.features();
        return features != null && features.contains(ApplicableAgeFeature.MANDATORY_SHARING);
    }

    private static Integer status(AgeSignalsAccessResult result) {
        return result == null ? null : result.ageSignalsStatus();
    }

    // Play's bands are 0-12, 13-15, 16-17, and 18 and over, which has no upper bound.
    static Result decide(AgeSignalsResult range) {
        Integer lower = range.ageLower();
        Integer upper = range.ageUpper();
        if (lower != null && lower >= 18) {
            return Result.OPEN;
        }
        if (upper != null && upper < 18) {
            return Result.UNDERAGE;
        }
        return Result.UNCONFIRMED;
    }
}
