// SPDX-License-Identifier: MIT
package com.layeredmemory.app;

import android.app.Activity;
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.Build;
import android.os.Bundle;
import android.view.View;
import android.webkit.ConsoleMessage;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.EditText;
import android.widget.TextView;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;

import java.net.URI;
import java.net.URLEncoder;
import java.util.List;

/**
 * Dual-mode mobile companion: live workbench WebView, native capture/recall,
 * and on-device SQLite when the phone is offline.
 */
public final class MainActivity extends Activity {
    private static final String PREFS = "layered_memory_mobile";
    private static final String LOOPBACK_URL = "http://127.0.0.1:8765";
    private static final String EMULATOR_URL = "http://10.0.2.2:8765";
    private static final String DEFAULT_LAN_URL = "http://192.168.1.1:8765";

    private EditText serverUrl;
    private EditText operatorToken;
    private TextView healthBadge;
    private TextView readonlyBadge;
    private TextView doctorCard;
    private WebView workbenchView;
    private View capturePanel;
    private View offlinePanel;
    private View connectionPanel;
    private EditText captureQuestion;
    private EditText captureAnswer;
    private EditText captureSource;
    private EditText searchQuery;
    private TextView captureStatus;
    private TextView offlineSummary;
    private TextView offlineList;
    private TextView offlineError;
    private LocalMemoryDbHelper db;
    private boolean lastReadOnly;
    private boolean inspectPendingOnly;
    private boolean serverOnline;
    private boolean workbenchLoaded;
    private final StringBuilder workbenchConsole = new StringBuilder();

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_main);
        db = new LocalMemoryDbHelper(this);

        serverUrl = (EditText) findViewById(R.id.server_url);
        operatorToken = (EditText) findViewById(R.id.operator_token);
        healthBadge = (TextView) findViewById(R.id.health_badge);
        readonlyBadge = (TextView) findViewById(R.id.readonly_badge);
        doctorCard = (TextView) findViewById(R.id.doctor_card);
        workbenchView = (WebView) findViewById(R.id.workbench_view);
        capturePanel = findViewById(R.id.capture_panel);
        offlinePanel = findViewById(R.id.offline_panel);
        connectionPanel = findViewById(R.id.connection_panel);
        captureQuestion = (EditText) findViewById(R.id.capture_question);
        captureAnswer = (EditText) findViewById(R.id.capture_answer);
        captureSource = (EditText) findViewById(R.id.capture_source);
        searchQuery = (EditText) findViewById(R.id.search_query);
        captureStatus = (TextView) findViewById(R.id.capture_status);
        offlineSummary = (TextView) findViewById(R.id.offline_summary);
        offlineList = (TextView) findViewById(R.id.offline_list);
        offlineError = (TextView) findViewById(R.id.offline_error);

        SharedPreferences prefs = getSharedPreferences(PREFS, MODE_PRIVATE);
        serverUrl.setText(prefs.getString("server_url", LOOPBACK_URL));
        operatorToken.setText(prefs.getString("operator_token", ""));

        WebSettings settings = workbenchView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setUseWideViewPort(true);
        settings.setLoadWithOverviewMode(true);
        workbenchView.setBackgroundColor(0xFF0B1020);
        workbenchView.setWebViewClient(
                new WebViewClient() {
                    @Override
                    public boolean onRenderProcessGone(WebView view, RenderProcessGoneDetail detail) {
                        doctorCard.setText("Doctor summary: WebView renderer restarted; reloading workbench");
                        if (Build.VERSION.SDK_INT >= 26) {
                            final String url = serverUrl.getText().toString().trim();
                            view.post(
                                    new Runnable() {
                                        @Override
                                        public void run() {
                                            view.loadUrl(url.endsWith("/") ? url : url + "/");
                                        }
                                    });
                        }
                        return true;
                    }
                });
        workbenchView.setWebChromeClient(
                new WebChromeClient() {
                    @Override
                    public boolean onConsoleMessage(ConsoleMessage consoleMessage) {
                        if (consoleMessage != null
                                && consoleMessage.messageLevel() == ConsoleMessage.MessageLevel.ERROR) {
                            if (workbenchConsole.length() < 2000) {
                                workbenchConsole
                                        .append(consoleMessage.message())
                                        .append(" @")
                                        .append(consoleMessage.lineNumber())
                                        .append('\n');
                            }
                        }
                        return super.onConsoleMessage(consoleMessage);
                    }
                });

        findViewById(R.id.profile_loopback)
                .setOnClickListener(
                        new View.OnClickListener() {
                            @Override
                            public void onClick(View v) {
                                applyProfile(LOOPBACK_URL, "loopback");
                            }
                        });
        findViewById(R.id.profile_emulator)
                .setOnClickListener(
                        new View.OnClickListener() {
                            @Override
                            public void onClick(View v) {
                                applyProfile(EMULATOR_URL, "emulator");
                            }
                        });
        findViewById(R.id.profile_lan)
                .setOnClickListener(
                        new View.OnClickListener() {
                            @Override
                            public void onClick(View v) {
                                SharedPreferences stored = getSharedPreferences(PREFS, MODE_PRIVATE);
                                String lan = stored.getString("lan_url", DEFAULT_LAN_URL);
                                String current = serverUrl.getText().toString().trim();
                                if (isLanUrl(current)) {
                                    lan = current;
                                }
                                applyProfile(lan, "lan");
                                Toast.makeText(
                                                MainActivity.this,
                                                "Edit the LAN URL, then tap Test Connection",
                                                Toast.LENGTH_SHORT)
                                        .show();
                            }
                        });
        findViewById(R.id.probe_connection)
                .setOnClickListener(
                        new View.OnClickListener() {
                            @Override
                            public void onClick(View v) {
                                probeAndMaybeLoadWorkbench(true);
                            }
                        });
        findViewById(R.id.toggle_connection)
                .setOnClickListener(
                        new View.OnClickListener() {
                            @Override
                            public void onClick(View v) {
                                boolean show = connectionPanel.getVisibility() != View.VISIBLE;
                                connectionPanel.setVisibility(show ? View.VISIBLE : View.GONE);
                            }
                        });
        findViewById(R.id.tab_workbench)
                .setOnClickListener(
                        new View.OnClickListener() {
                            @Override
                            public void onClick(View v) {
                                showTab(0);
                                maybeLoadWorkbench();
                            }
                        });
        findViewById(R.id.tab_capture)
                .setOnClickListener(
                        new View.OnClickListener() {
                            @Override
                            public void onClick(View v) {
                                showTab(1);
                            }
                        });
        findViewById(R.id.tab_offline)
                .setOnClickListener(
                        new View.OnClickListener() {
                            @Override
                            public void onClick(View v) {
                                showTab(2);
                                refreshOffline();
                            }
                        });
        ((Button) findViewById(R.id.record_remote))
                .setOnClickListener(
                        new View.OnClickListener() {
                            @Override
                            public void onClick(View v) {
                                recordRemote();
                            }
                        });
        ((Button) findViewById(R.id.record_local))
                .setOnClickListener(
                        new View.OnClickListener() {
                            @Override
                            public void onClick(View v) {
                                recordLocal();
                            }
                        });
        ((Button) findViewById(R.id.search_remote))
                .setOnClickListener(
                        new View.OnClickListener() {
                            @Override
                            public void onClick(View v) {
                                searchRemote();
                            }
                        });
        ((Button) findViewById(R.id.search_local))
                .setOnClickListener(
                        new View.OnClickListener() {
                            @Override
                            public void onClick(View v) {
                                searchLocal();
                            }
                        });
        ((Button) findViewById(R.id.load_doctor))
                .setOnClickListener(
                        new View.OnClickListener() {
                            @Override
                            public void onClick(View v) {
                                loadDoctor();
                            }
                        });
        ((Button) findViewById(R.id.sync_to_server))
                .setOnClickListener(
                        new View.OnClickListener() {
                            @Override
                            public void onClick(View v) {
                                syncPending(false);
                            }
                        });
        ((Button) findViewById(R.id.retry_failed_sync))
                .setOnClickListener(
                        new View.OnClickListener() {
                            @Override
                            public void onClick(View v) {
                                syncPending(true);
                            }
                        });
        ((Button) findViewById(R.id.inspect_pending))
                .setOnClickListener(
                        new View.OnClickListener() {
                            @Override
                            public void onClick(View v) {
                                inspectPendingOnly = true;
                                refreshOffline();
                            }
                        });
        ((Button) findViewById(R.id.show_all_offline))
                .setOnClickListener(
                        new View.OnClickListener() {
                            @Override
                            public void onClick(View v) {
                                inspectPendingOnly = false;
                                refreshOffline();
                            }
                        });
        ((Button) findViewById(R.id.clear_synced))
                .setOnClickListener(
                        new View.OnClickListener() {
                            @Override
                            public void onClick(View v) {
                                int removed = db.clearSynced();
                                inspectPendingOnly = false;
                                refreshOffline();
                                offlineError.setText("");
                                Toast.makeText(
                                                MainActivity.this,
                                                "Cleared " + removed + " synced item(s)",
                                                Toast.LENGTH_SHORT)
                                        .show();
                            }
                        });

        boolean shared = handleShareIntent(getIntent());
        if (!shared) {
            showTab(0);
        }
        probeAndMaybeLoadWorkbench(false);
        refreshOffline();
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        handleShareIntent(intent);
    }

    @Override
    protected void onPause() {
        persistConnection();
        super.onPause();
    }

    @Override
    protected void onDestroy() {
        if (db != null) {
            db.close();
        }
        super.onDestroy();
    }

    private void applyProfile(String url, String profile) {
        serverUrl.setText(url);
        persistConnection();
        getSharedPreferences(PREFS, MODE_PRIVATE).edit().putString("connection_profile", profile).apply();
        probeAndMaybeLoadWorkbench(true);
    }

    private static boolean isLanUrl(String raw) {
        try {
            URI uri = URI.create(raw.trim());
            String host = uri.getHost();
            if (host == null) {
                return false;
            }
            String h = host.toLowerCase();
            if ("127.0.0.1".equals(h) || "localhost".equals(h) || "10.0.2.2".equals(h) || "10.0.3.2".equals(h)) {
                return false;
            }
            return ServerClient.isLocalDevHost(h);
        } catch (Exception exc) {
            return false;
        }
    }

    private boolean handleShareIntent(Intent intent) {
        if (intent == null) {
            return false;
        }
        if (!Intent.ACTION_SEND.equals(intent.getAction())) {
            return false;
        }
        String type = intent.getType();
        if (type == null || !type.startsWith("text/")) {
            return false;
        }
        CharSequence extra = intent.getCharSequenceExtra(Intent.EXTRA_TEXT);
        if (extra == null) {
            return false;
        }
        String shared = extra.toString();
        captureAnswer.setText(shared);
        if (captureQuestion.getText().toString().trim().isEmpty()) {
            captureQuestion.setText("shared note");
        }
        showTab(1);
        captureStatus.setText("Shared text loaded into Quick-Capture.");
        return true;
    }

    private void showTab(int index) {
        workbenchView.setVisibility(index == 0 ? View.VISIBLE : View.GONE);
        capturePanel.setVisibility(index == 1 ? View.VISIBLE : View.GONE);
        offlinePanel.setVisibility(index == 2 ? View.VISIBLE : View.GONE);
    }

    private void maybeLoadWorkbench() {
        if (!serverOnline || workbenchView == null) {
            return;
        }
        final String url = serverUrl.getText().toString().trim();
        workbenchConsole.setLength(0);
        workbenchLoaded = true;
        workbenchView.loadUrl(url.endsWith("/") ? url : url + "/");
    }

    private void persistConnection() {
        String url = serverUrl.getText().toString().trim();
        SharedPreferences.Editor editor =
                getSharedPreferences(PREFS, MODE_PRIVATE)
                        .edit()
                        .putString("server_url", url)
                        .putString("operator_token", operatorToken.getText().toString().trim());
        if (isLanUrl(url)) {
            editor.putString("lan_url", url);
        }
        editor.apply();
    }

    private ServerClient client() {
        persistConnection();
        return new ServerClient(
                serverUrl.getText().toString().trim(), operatorToken.getText().toString().trim());
    }

    private void probeAndMaybeLoadWorkbench(final boolean toastOnError) {
        final String url = serverUrl.getText().toString().trim();
        if (!ServerClient.isAllowedDevUrl(url)) {
            healthBadge.setText("blocked host");
            healthBadge.setTextColor(getColor(R.color.danger));
            doctorCard.setText("Doctor summary: HTTP is limited to loopback, emulator, and LAN hosts");
            if (toastOnError) {
                Toast.makeText(this, "HTTP is limited to loopback, emulator, and LAN hosts", Toast.LENGTH_LONG)
                        .show();
            }
            return;
        }
        healthBadge.setText("probing…");
        doctorCard.setText("Doctor summary: testing " + url);
        new Thread(
                        new Runnable() {
                            @Override
                            public void run() {
                                String healthText = "offline";
                                int healthColor = R.color.danger;
                                String readOnlyText = "";
                                String doctorText = "Doctor summary: server unreachable";
                                boolean loadWorkbench = false;
                                try {
                                    ServerClient api = client();
                                    ServerClient.Response health = api.get("/api/health");
                                    if (health.status == 200) {
                                        healthText = "online";
                                        healthColor = R.color.ok;
                                        loadWorkbench = true;
                                        doctorText = "Doctor summary: health ok";
                                        if (health.json != null) {
                                            doctorText += " version=" + health.json.optString("version", "?");
                                        }
                                    }
                                    String token = operatorToken.getText().toString().trim();
                                    if (!token.isEmpty()) {
                                        ServerClient.Response caps = api.get("/api/workbench/capabilities");
                                        if (caps.ok()) {
                                            lastReadOnly = caps.json.optBoolean("read_only", false);
                                            readOnlyText = lastReadOnly ? "read-only" : "writable";
                                            int modules =
                                                    caps.json.optJSONArray("modules") == null
                                                            ? 0
                                                            : caps.json.optJSONArray("modules").length();
                                            doctorText +=
                                                    " · capabilities read_only="
                                                            + lastReadOnly
                                                            + " modules="
                                                            + modules;
                                        } else {
                                            doctorText += " · capabilities " + caps.status;
                                            if (caps.json != null) {
                                                doctorText += " " + caps.json.optString("error", "");
                                            }
                                        }
                                        ServerClient.Response doctor = api.get("/api/health/doctor");
                                        if (doctor.status == 200 && doctor.json != null) {
                                            JSONObject report = doctor.json.optJSONObject("report");
                                            if (report != null) {
                                                doctorText += " · doctor status=" + report.optString("status");
                                            } else {
                                                doctorText += " · doctor ok";
                                            }
                                        } else if (doctor.status != 0) {
                                            doctorText += " · doctor " + doctor.status;
                                        }
                                    } else {
                                        doctorText += " · paste X-LM-Operator-Token for capabilities / read-only badge";
                                    }
                                } catch (Exception exc) {
                                    healthText = "offline";
                                    healthColor = R.color.warn;
                                    doctorText = "Doctor summary: " + exc.getMessage();
                                }
                                final String healthFinal = healthText;
                                final int colorFinal = healthColor;
                                final String readOnlyFinal = readOnlyText;
                                final String doctorFinal = doctorText;
                                final boolean loadFinal = loadWorkbench;
                                runOnUiThread(
                                        new Runnable() {
                                            @Override
                                            public void run() {
                                                healthBadge.setText(healthFinal);
                                                healthBadge.setTextColor(getColor(colorFinal));
                                                readonlyBadge.setText(readOnlyFinal);
                                                doctorCard.setText(doctorFinal);
                                                serverOnline = loadFinal;
                                                if (loadFinal) {
                                                    connectionPanel.setVisibility(View.GONE);
                                                }
                                                if (loadFinal && workbenchLoaded && workbenchView.getVisibility() == View.VISIBLE) {
                                                    maybeLoadWorkbench();
                                                } else if (!loadFinal) {
                                                    workbenchLoaded = false;
                                                    if (toastOnError) {
                                                        captureStatus.setText("Server probe failed for " + url);
                                                    }
                                                }
                                            }
                                        });
                            }
                        })
                .start();
    }

    private void recordRemote() {
        if (lastReadOnly) {
            captureStatus.setText("Server is read-only; saved locally instead.");
            recordLocal();
            return;
        }
        final String question = captureQuestion.getText().toString().trim();
        final String answer = captureAnswer.getText().toString().trim();
        final String source = captureSource.getText().toString().trim();
        if (question.isEmpty() || answer.isEmpty() || source.isEmpty()) {
            captureStatus.setText("question, answer, and source_key are required");
            return;
        }
        captureStatus.setText("recording…");
        new Thread(
                        new Runnable() {
                            @Override
                            public void run() {
                                String message;
                                try {
                                    JSONObject payload = new JSONObject();
                                    payload.put("question", question);
                                    payload.put("answer", answer);
                                    payload.put("source_key", source);
                                    ServerClient.Response res = client().post("/api/record", payload);
                                    if (res.ok()) {
                                        message = "Recorded point_id=" + res.json.opt("point_id");
                                    } else {
                                        message = "Record failed: " + describeFailure(res);
                                    }
                                } catch (Exception exc) {
                                    message = "Record error: " + exc.getMessage();
                                }
                                final String out = message;
                                runOnUiThread(
                                        new Runnable() {
                                            @Override
                                            public void run() {
                                                captureStatus.setText(out);
                                            }
                                        });
                            }
                        })
                .start();
    }

    private void recordLocal() {
        String question = captureQuestion.getText().toString().trim();
        String answer = captureAnswer.getText().toString().trim();
        String source = captureSource.getText().toString().trim();
        if (question.isEmpty() || answer.isEmpty()) {
            captureStatus.setText("question and answer are required");
            return;
        }
        if (source.isEmpty()) {
            source = "android-offline";
        }
        long id = db.insertCapture(question, answer, source);
        captureStatus.setText("Saved offline capture #" + id);
        refreshOffline();
    }

    private void searchRemote() {
        final String query = searchQuery.getText().toString().trim();
        captureStatus.setText("searching…");
        new Thread(
                        new Runnable() {
                            @Override
                            public void run() {
                                String message;
                                try {
                                    ServerClient api = client();
                                    String encoded = URLEncoder.encode(query, "UTF-8");
                                    ServerClient.Response res = api.get("/api/search?query=" + encoded + "&limit=10");
                                    if (!res.ok()) {
                                        JSONObject payload = new JSONObject();
                                        payload.put("query", query);
                                        payload.put("limit", 10);
                                        res = api.post("/api/search", payload);
                                    }
                                    if (!res.ok()) {
                                        res = api.get("/api/recall/explain?query=" + encoded + "&limit=10");
                                    }
                                    message = formatSearch(res);
                                } catch (Exception exc) {
                                    message = "Search error: " + exc.getMessage();
                                }
                                final String out = message;
                                runOnUiThread(
                                        new Runnable() {
                                            @Override
                                            public void run() {
                                                captureStatus.setText(out);
                                            }
                                        });
                            }
                        })
                .start();
    }

    private void searchLocal() {
        List<LocalMemoryDbHelper.Capture> hits = db.search(searchQuery.getText().toString());
        captureStatus.setText(formatLocal(hits));
    }

    private void loadDoctor() {
        captureStatus.setText("loading doctor…");
        new Thread(
                        new Runnable() {
                            @Override
                            public void run() {
                                String message;
                                try {
                                    ServerClient api = client();
                                    ServerClient.Response caps = api.get("/api/workbench/capabilities");
                                    ServerClient.Response doctor = api.get("/api/health/doctor");
                                    StringBuilder sb = new StringBuilder();
                                    if (caps.json != null) {
                                        sb.append("capabilities read_only=")
                                                .append(caps.json.optBoolean("read_only", false))
                                                .append(" modules=")
                                                .append(caps.json.optJSONArray("modules") == null
                                                        ? 0
                                                        : caps.json.optJSONArray("modules").length())
                                                .append('\n');
                                    } else {
                                        sb.append("capabilities: ").append(caps.status).append('\n');
                                    }
                                    if (doctor.json != null) {
                                        JSONObject report = doctor.json.optJSONObject("report");
                                        if (report != null) {
                                            sb.append("doctor status=").append(report.optString("status"));
                                        } else {
                                            sb.append(doctor.body);
                                        }
                                    } else {
                                        sb.append("doctor: ").append(doctor.status);
                                    }
                                    message = sb.toString();
                                } catch (Exception exc) {
                                    message = "Doctor error: " + exc.getMessage();
                                }
                                final String out = message;
                                runOnUiThread(
                                        new Runnable() {
                                            @Override
                                            public void run() {
                                                captureStatus.setText(out);
                                                doctorCard.setText("Doctor summary: " + out.replace('\n', ' '));
                                            }
                                        });
                            }
                        })
                .start();
    }

    private void syncPending(final boolean failedOnly) {
        offlineSummary.setText(failedOnly ? "retrying failed syncs…" : "syncing…");
        offlineError.setText("");
        new Thread(
                        new Runnable() {
                            @Override
                            public void run() {
                                int synced = 0;
                                int failed = 0;
                                StringBuilder errors = new StringBuilder();
                                try {
                                    ServerClient api = client();
                                    List<LocalMemoryDbHelper.Capture> pending = db.listPending();
                                    for (int i = 0; i < pending.size(); i++) {
                                        LocalMemoryDbHelper.Capture item = pending.get(i);
                                        if (failedOnly
                                                && (item.lastError == null || item.lastError.trim().isEmpty())) {
                                            continue;
                                        }
                                        JSONObject payload = new JSONObject();
                                        payload.put("question", item.question);
                                        payload.put("answer", item.answer);
                                        payload.put("source_key", item.sourceKey);
                                        ServerClient.Response res = api.post("/api/record", payload);
                                        if (res.ok()) {
                                            db.markSynced(item.id, res.json.optLong("point_id", 0L));
                                            synced++;
                                        } else {
                                            JSONObject proposal = new JSONObject();
                                            proposal.put("action", "create");
                                            JSONObject inner = new JSONObject();
                                            inner.put("kind", "fact");
                                            inner.put("summary", item.question + " — " + item.answer);
                                            inner.put("scope", "user");
                                            proposal.put("payload", inner);
                                            proposal.put("rationale", "android offline sync");
                                            ServerClient.Response staged = api.post("/api/staging/propose", proposal);
                                            if (staged.ok()) {
                                                db.markSynced(item.id, 0L);
                                                synced++;
                                            } else {
                                                failed++;
                                                String detail =
                                                        " #"
                                                                + item.id
                                                                + " record="
                                                                + describeFailure(res)
                                                                + "; staging="
                                                                + describeFailure(staged);
                                                db.markFailed(item.id, detail.trim());
                                                if (errors.length() < 1500) {
                                                    errors.append(detail).append('\n');
                                                }
                                            }
                                        }
                                    }
                                } catch (Exception exc) {
                                    failed++;
                                    String detail = exc.getMessage() == null ? "sync failed" : exc.getMessage();
                                    errors.append(detail);
                                    List<LocalMemoryDbHelper.Capture> pending = db.listPending();
                                    for (int i = 0; i < pending.size(); i++) {
                                        db.markFailed(pending.get(i).id, detail);
                                    }
                                }
                                final String summary = "synced=" + synced + " failed=" + failed;
                                final String errorText = errors.toString().trim();
                                runOnUiThread(
                                        new Runnable() {
                                            @Override
                                            public void run() {
                                                refreshOffline();
                                                offlineSummary.setText(summary + " · " + offlineSummary.getText());
                                                offlineError.setText(errorText);
                                            }
                                        });
                            }
                        })
                .start();
    }

    private void refreshOffline() {
        int pending = db.pendingCount();
        int synced = db.syncedCount();
        int stored = db.storedCount();
        int failed = db.failedCount();
        offlineSummary.setText(
                "pending: "
                        + pending
                        + " · synced: "
                        + synced
                        + " · stored: "
                        + stored
                        + (failed > 0 ? " · failed: " + failed : "")
                        + (inspectPendingOnly ? " · showing pending" : ""));
        List<LocalMemoryDbHelper.Capture> rows = inspectPendingOnly ? db.listPending() : db.listRecent();
        offlineList.setText(formatLocal(rows));
    }

    private static String describeFailure(ServerClient.Response res) {
        if (res == null) {
            return "no response";
        }
        if (res.json != null) {
            String err = res.json.optString("error", "");
            if (err.length() > 0) {
                return res.status + " " + err;
            }
        }
        String body = res.body == null ? "" : res.body;
        if (body.length() > 180) {
            body = body.substring(0, 180);
        }
        return res.status + (body.isEmpty() ? "" : " " + body);
    }

    private static String formatLocal(List<LocalMemoryDbHelper.Capture> rows) {
        if (rows.isEmpty()) {
            return "(no local captures)";
        }
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < rows.size(); i++) {
            LocalMemoryDbHelper.Capture row = rows.get(i);
            sb.append('#')
                    .append(row.id)
                    .append(row.synced ? " synced" : " pending")
                    .append(" · ")
                    .append(row.question)
                    .append(" → ")
                    .append(row.answer);
            if (!row.synced && row.lastError != null && row.lastError.length() > 0) {
                sb.append(" · error: ").append(row.lastError);
            }
            sb.append('\n');
        }
        return sb.toString();
    }

    private static String formatSearch(ServerClient.Response res) {
        if (res.json == null) {
            return "Search failed: " + describeFailure(res);
        }
        JSONArray hits = res.json.optJSONArray("hits");
        if (hits == null) {
            hits = res.json.optJSONArray("results");
        }
        if (hits == null) {
            return res.body;
        }
        if (hits.length() == 0) {
            JSONArray pointIds = res.json.optJSONArray("point_ids");
            if (pointIds != null && pointIds.length() > 0) {
                StringBuilder points = new StringBuilder("point hits:");
                for (int i = 0; i < pointIds.length(); i++) {
                    points.append(" #").append(pointIds.opt(i));
                }
                return points.toString();
            }
            return "(no hits)";
        }
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < hits.length(); i++) {
            JSONObject hit = hits.optJSONObject(i);
            if (hit == null) {
                continue;
            }
            String summary = hit.optString("summary", "");
            if (summary.length() == 0 || "null".equals(summary)) {
                if (hit.optBoolean("summary_redacted_l1", false)) {
                    summary = "[L1 summary redacted]";
                } else {
                    summary = hit.optString("question", hit.optString("memory_id", "?"));
                }
            }
            sb.append(hit.optString("memory_id", "?"))
                    .append(" · ")
                    .append(hit.optString("level", ""))
                    .append(" · ")
                    .append(summary)
                    .append('\n');
        }
        return sb.toString();
    }
}
