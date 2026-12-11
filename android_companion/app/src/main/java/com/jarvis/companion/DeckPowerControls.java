package com.jarvis.companion;

import android.app.Activity;
import android.app.AlertDialog;

import org.json.JSONObject;

import java.util.function.Consumer;

final class DeckPowerControls {
    private final Activity activity;
    private final PhoneApiClient api;
    private final Consumer<String> report;
    private final java.util.function.Function<String, String> errorMessage;
    private boolean busy;

    DeckPowerControls(Activity activity, PhoneApiClient api, Consumer<String> report,
                      java.util.function.Function<String, String> errorMessage) {
        this.activity = activity;
        this.api = api;
        this.report = report;
        this.errorMessage = errorMessage;
    }

    void open() {
        request("status", state -> {
            String detail = switch (state) {
                case "managed" -> "JARVIS applied Windows Power Saver. Restore the previous plan when you’re done.";
                case "already-saving" -> "Windows is already using Power Saver. JARVIS has no previous plan to restore.";
                case "changed" -> "The Windows plan changed outside JARVIS. Keep the current plan to clear the old recovery record.";
                case "available" -> "Power Saver uses the existing Windows plan, including its idle and display timeouts.";
                default -> "Windows has no supported Power Saver plan.";
            };
            report.accept(detail);
            AlertDialog.Builder dialog = new AlertDialog.Builder(activity)
                    .setTitle("Windows power plan").setMessage(detail)
                    .setNegativeButton(android.R.string.cancel, null);
            if ("available".equals(state)) {
                dialog.setPositiveButton("Apply Power Saver", (view, choice) -> change("enter"));
            } else if ("managed".equals(state)) {
                dialog.setPositiveButton("Restore previous plan", (view, choice) -> change("exit"));
            } else if ("changed".equals(state)) {
                dialog.setPositiveButton("Keep current plan", (view, choice) -> change("exit"));
            }
            dialog.show();
        });
    }

    private void change(String operation) {
        request(operation, state -> report.accept(switch (state) {
            case "managed" -> "Windows confirmed Power Saver.";
            case "already-saving" -> "Windows was already using Power Saver.";
            case "restored" -> "Windows restored the previous power plan.";
            case "unchanged" -> "Windows had already changed plans. The current plan was kept.";
            case "unmanaged" -> "JARVIS has no previous plan to restore.";
            default -> "Windows did not confirm the power plan.";
        }));
    }

    private void request(String operation, Consumer<String> finished) {
        if (busy) return;
        busy = true;
        report.accept("Checking Windows power plan…");
        new Thread(() -> {
            String state = "";
            String error = "";
            try {
                String action = "power-saving-" + operation;
                JSONObject reply = api.commandDeck(new JSONObject().put("action", action));
                if (reply.optBoolean("ok") && action.equals(reply.optString("action"))) {
                    state = reply.optString("power");
                }
            } catch (PhoneApiClient.DeckResponseException failure) {
                error = switch (failure.reason) {
                    case "request-failed", "not-configured", "action-rejected", "not-installed-or-unsupported" ->
                            "Windows power controls need the updated Oracle Deck service and Windows worker.";
                    case "power-plan-unavailable" -> "Power Saver is unavailable on this PC.";
                    case "power-plan-changed" -> "The Windows power plan changed outside JARVIS. Review it on Windows.";
                    case "power-plan-unconfirmed" -> "Windows could not confirm the plan. Check Power Options before retrying.";
                    default -> errorMessage.apply(failure.reason);
                };
            } catch (Exception failure) {
                error = errorMessage.apply("unconfirmed");
            }
            String result = state, detail = error;
            activity.runOnUiThread(() -> {
                busy = false;
                if (activity.isFinishing() || activity.isDestroyed()) return;
                if (result.isEmpty()) report.accept(detail.isEmpty() ? errorMessage.apply("unconfirmed") : detail);
                else finished.accept(result);
            });
        }, "jarvis-deck-power").start();
    }
}
