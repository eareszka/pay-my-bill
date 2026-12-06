package app.yearnly.android;

import static org.junit.Assert.assertEquals;

import android.app.Activity;
import com.google.android.gms.tasks.Task;
import com.google.android.play.agesignals.AgeSignalsAccessRequest;
import com.google.android.play.agesignals.AgeSignalsAccessResult;
import com.google.android.play.agesignals.AgeSignalsException;
import com.google.android.play.agesignals.AgeSignalsManager;
import com.google.android.play.agesignals.AgeSignalsRequest;
import com.google.android.play.agesignals.AgeSignalsResult;
import com.google.android.play.agesignals.ApplicableAgeFeaturesRequest;
import com.google.android.play.agesignals.ApplicableAgeFeaturesResult;
import com.google.android.play.agesignals.model.AgeRangeSource;
import com.google.android.play.agesignals.model.AgeSignalsErrorCode;
import com.google.android.play.agesignals.model.AgeSignalsStatus;
import com.google.android.play.agesignals.model.ApplicableAgeFeature;
import com.google.android.play.agesignals.testing.FakeAgeSignalsManager;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import org.junit.Test;

/** The age check's rule (ADR 0024), run against Google's fake Age Signals manager. */
public class AgeCheckTest {

    private final FakeAgeSignalsManager fake = new FakeAgeSignalsManager();
    private final List<String> calls = new ArrayList<>();

    // Runs the check on this thread, recording which of Play's calls it made.
    private AgeCheck.Result check() {
        AgeSignalsManager recording = new AgeSignalsManager() {
            @Override
            public Task<ApplicableAgeFeaturesResult> getApplicableAgeFeatures(ApplicableAgeFeaturesRequest request) {
                calls.add("features");
                return fake.getApplicableAgeFeatures(request);
            }

            @Override
            public Task<AgeSignalsAccessResult> requestAgeSignalsAccess(AgeSignalsAccessRequest request) {
                calls.add("access");
                return fake.requestAgeSignalsAccess(request);
            }

            @Override
            public Task<AgeSignalsResult> checkAgeSignals(AgeSignalsRequest request) {
                calls.add("range");
                return fake.checkAgeSignals(request);
            }
        };
        AgeCheck.Result[] result = new AgeCheck.Result[1];
        new AgeCheck(recording, Runnable::run).run(new Activity(), done -> result[0] = done);
        return result[0];
    }

    private void lawApplies() {
        fake.setNextApplicableAgeFeaturesResult(
            ApplicableAgeFeaturesResult.builder().setFeatures(Collections.singleton(ApplicableAgeFeature.MANDATORY_SHARING)).build()
        );
    }

    private void access(int status) {
        fake.setNextAgeSignalsAccessResult(AgeSignalsAccessResult.builder().setAgeSignalsStatus(status).build());
    }

    private static AgeSignalsResult range(Integer lower, Integer upper) {
        AgeSignalsResult.Builder builder = AgeSignalsResult.builder().setAgeRangeSource(AgeRangeSource.TIER_C);
        if (lower != null) {
            builder.setAgeLower(lower);
        }
        if (upper != null) {
            builder.setAgeUpper(upper);
        }
        return builder.build();
    }

    @Test
    public void opensWithoutAskingWhereNoLawApplies() {
        fake.setNextApplicableAgeFeaturesResult(ApplicableAgeFeaturesResult.builder().setFeatures(Collections.emptySet()).build());
        assertEquals(AgeCheck.Result.OPEN, check());
        assertEquals(Arrays.asList("features"), calls);
    }

    @Test
    public void opensWhenPlayCantSayWhetherTheLawApplies() {
        fake.setNextApplicableAgeFeaturesException(new AgeSignalsException(AgeSignalsErrorCode.PLAY_STORE_NOT_FOUND));
        assertEquals(AgeCheck.Result.OPEN, check());
        assertEquals(Arrays.asList("features"), calls);
    }

    @Test
    public void opensForAnAdultWhereTheLawApplies() {
        lawApplies();
        access(AgeSignalsStatus.SHARED);
        fake.setNextAgeSignalsResult(range(18, null));
        assertEquals(AgeCheck.Result.OPEN, check());
        assertEquals(Arrays.asList("features", "access", "range"), calls);
    }

    @Test
    public void staysClosedUnder18() {
        lawApplies();
        access(AgeSignalsStatus.SHARED);
        fake.setNextAgeSignalsResult(range(16, 17));
        assertEquals(AgeCheck.Result.UNDERAGE, check());
    }

    @Test
    public void staysClosedWhenTheRangeIsNotShared() {
        lawApplies();
        access(AgeSignalsStatus.NOT_SHARED);
        assertEquals(AgeCheck.Result.UNCONFIRMED, check());
        // The range is asked for only after access is SHARED, as Google's docs say.
        assertEquals(Arrays.asList("features", "access"), calls);
    }

    @Test
    public void sendsThePersonToPlayWhenItMustVerifyTheirAge() {
        lawApplies();
        access(AgeSignalsStatus.VERIFICATION_REQUIRED);
        assertEquals(AgeCheck.Result.VERIFY_IN_PLAY, check());
        assertEquals(Arrays.asList("features", "access"), calls);
    }

    @Test
    public void staysClosedOnAnUnknownStatus() {
        lawApplies();
        access(AgeSignalsStatus.UNSPECIFIED);
        assertEquals(AgeCheck.Result.UNCONFIRMED, check());
    }

    @Test
    public void staysClosedWhenAccessFailsWhereTheLawApplies() {
        lawApplies();
        fake.setNextRequestAgeSignalsAccessException(new AgeSignalsException(AgeSignalsErrorCode.NETWORK_ERROR));
        assertEquals(AgeCheck.Result.UNCONFIRMED, check());
    }

    @Test
    public void staysClosedWhenTheRangeFails() {
        lawApplies();
        access(AgeSignalsStatus.SHARED);
        fake.setNextAgeSignalsException(new AgeSignalsException(AgeSignalsErrorCode.NETWORK_ERROR));
        assertEquals(AgeCheck.Result.UNCONFIRMED, check());
    }

    @Test
    public void staysClosedWhenSharedWithoutARange() {
        lawApplies();
        access(AgeSignalsStatus.SHARED);
        fake.setNextAgeSignalsResult(range(null, null));
        assertEquals(AgeCheck.Result.UNCONFIRMED, check());
    }

    @Test
    public void readsEachOfPlaysBands() {
        assertEquals(AgeCheck.Result.UNDERAGE, AgeCheck.decide(range(0, 12)));
        assertEquals(AgeCheck.Result.UNDERAGE, AgeCheck.decide(range(13, 15)));
        assertEquals(AgeCheck.Result.UNDERAGE, AgeCheck.decide(range(16, 17)));
        assertEquals(AgeCheck.Result.OPEN, AgeCheck.decide(range(18, null)));
        assertEquals(AgeCheck.Result.UNCONFIRMED, AgeCheck.decide(range(null, null)));
    }
}
