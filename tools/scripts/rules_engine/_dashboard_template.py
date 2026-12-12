"""仪表盘 HTML 模板（自 dashboard 门面拆分，见第二波拆分；AST 逐字搬移）。"""

from __future__ import annotations

__all__ = ["HTML_TEMPLATE"]


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>ADG Quality Dashboard</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js@4"></script>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
               background: #0f172a; color: #e2e8f0; }
        .header { background: #1e293b; padding: 20px 40px; border-bottom: 1px solid #334155; }
        .header h1 { font-size: 24px; color: #f8fafc; }
        .header .subtitle { color: #94a3b8; font-size: 14px; margin-top: 4px; }
        .container { max-width: 1200px; margin: 0 auto; padding: 24px; }
        .stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 24px; }
        .stat-card { background: #1e293b; border-radius: 12px; padding: 20px; border: 1px solid #334155; }
        .stat-card .label { color: #94a3b8; font-size: 13px; text-transform: uppercase; }
        .stat-card .value { font-size: 32px; font-weight: 700; margin-top: 4px; }
        .stat-card .value.green { color: #22c55e; }
        .stat-card .value.red { color: #ef4444; }
        .stat-card .value.yellow { color: #eab308; }
        .stat-card .value.blue { color: #3b82f6; }
        .chart-container { background: #1e293b; border-radius: 12px; padding: 24px;
                          border: 1px solid #334155; margin-bottom: 24px; }
        .chart-container h2 { font-size: 16px; margin-bottom: 16px; color: #f8fafc; }
        .chart-wrapper { height: 300px; position: relative; }
        .chart-half { display: grid; grid-template-columns: 1fr 1fr; gap: 24px; margin-bottom: 24px; }
        table { width: 100%; border-collapse: collapse; }
        th, td { padding: 12px 16px; text-align: left; border-bottom: 1px solid #334155; }
        th { color: #94a3b8; font-size: 12px; text-transform: uppercase; font-weight: 600; }
        td { font-size: 14px; }
        .badge { padding: 2px 8px; border-radius: 6px; font-size: 12px; font-weight: 600; }
        .badge-error { background: #7f1d1d; color: #fca5a5; }
        .badge-warning { background: #713f12; color: #fde047; }
        .badge-pass { background: #14532d; color: #86efac; }
        .badge-fail { background: #7f1d1d; color: #fca5a5; }
        .arrow-up { color: #ef4444; }
        .arrow-down { color: #22c55e; }
        .comparison-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; margin-bottom: 24px; }
    </style>
</head>
<body>
    <div class="header">
        <h1>📊 ADG Quality Dashboard</h1>
        <div class="subtitle">Code quality monitoring and trends</div>
    </div>
    <div class="container">
        <div class="stats">
            <div class="stat-card">
                <div class="label">Total Files</div>
                <div class="value blue" id="total-files">-</div>
            </div>
            <div class="stat-card">
                <div class="label">Errors</div>
                <div class="value red" id="total-errors">-</div>
            </div>
            <div class="stat-card">
                <div class="label">Warnings</div>
                <div class="value yellow" id="total-warnings">-</div>
            </div>
            <div class="stat-card">
                <div class="label">Status</div>
                <div class="value green" id="status">-</div>
            </div>
        </div>

        <div class="comparison-grid" id="comparison-cards"></div>

        <div class="chart-half">
            <div class="chart-container">
                <h2>Quality Trend (14 days)</h2>
                <div class="chart-wrapper">
                    <canvas id="trendChart"></canvas>
                </div>
            </div>
            <div class="chart-container">
                <h2>Language Distribution</h2>
                <div class="chart-wrapper">
                    <canvas id="langChart"></canvas>
                </div>
            </div>
        </div>

        <div class="chart-container">
            <h2>Latest File Results</h2>
            <table>
                <thead>
                    <tr><th>File</th><th>Language</th><th>Errors</th><th>Warnings</th><th>Status</th></tr>
                </thead>
                <tbody id="file-results"></tbody>
            </table>
        </div>
    </div>

    <script>
        const trendData = {{trend_data | safe}};
        const latestReport = {{latest_report | safe}};
        const languageData = {{language_data | safe}};
        const comparisonData = {{comparison_data | safe}};

        // ── Stats Cards ──
        if (latestReport) {
            document.getElementById('total-files').textContent = latestReport.summary?.total_files || 0;
            document.getElementById('total-errors').textContent = latestReport.summary?.errors || 0;
            document.getElementById('total-warnings').textContent = latestReport.summary?.warnings || 0;
            const errors = latestReport.summary?.errors || 0;
            document.getElementById('status').textContent = errors > 0 ? 'FAIL' : 'PASS';
            document.getElementById('status').className = 'value ' + (errors > 0 ? 'red' : 'green');
        }

        // ── Comparison Cards ──
        if (comparisonData) {
            const grid = document.getElementById('comparison-cards');
            const cards = [
                { label: 'Errors vs Last Run', val: comparisonData.current_errors,
                  change: comparisonData.errors_change, prev: comparisonData.previous_errors },
                { label: 'Warnings vs Last Run', val: comparisonData.current_warnings,
                  change: comparisonData.warnings_change, prev: comparisonData.previous_warnings },
                { label: 'Change Trend', val: '',
                  change: (comparisonData.errors_change + comparisonData.warnings_change) / 2,
                  prev: '' },
            ];
            cards.forEach(c => {
                const dir = c.change < 0 ? '↓' : (c.change > 0 ? '↑' : '→');
                const cls = c.change < 0 ? 'arrow-down' : (c.change > 0 ? 'arrow-up' : '');
                const div = document.createElement('div');
                div.className = 'stat-card';
                div.innerHTML = `<div class="label">${c.label}</div>
                    <div class="value" style="font-size:24px">${c.val} <span class="${cls}">${dir}${Math.abs(c.change)}%</span></div>`;
                grid.appendChild(div);
            });
        }

        // ── Trend Chart (14 days default) ──
        const trendData14 = trendData.slice(-14);
        if (trendData14.length > 0) {
            new Chart(document.getElementById('trendChart'), {
                type: 'line',
                data: {
                    labels: trendData14.map(d => d.timestamp?.split('T')[0] || ''),
                    datasets: [{
                        label: 'Errors',
                        data: trendData14.map(d => d.errors),
                        borderColor: '#ef4444',
                        backgroundColor: '#ef444440',
                        fill: true,
                    }, {
                        label: 'Warnings',
                        data: trendData14.map(d => d.warnings),
                        borderColor: '#eab308',
                        backgroundColor: '#eab30840',
                        fill: true,
                    }, {
                        label: 'Passed',
                        data: trendData14.map(d => d.passed),
                        borderColor: '#22c55e',
                        backgroundColor: '#22c55e20',
                        fill: true,
                        borderDash: [5, 5],
                    }, {
                        label: 'Failed',
                        data: trendData14.map(d => d.failed),
                        borderColor: '#f43f5e',
                        backgroundColor: '#f43f5e20',
                        fill: true,
                        borderDash: [3, 3],
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    scales: { y: { beginAtZero: true } },
                    plugins: { legend: { labels: { color: '#e2e8f0' } } }
                }
            });
        }

        // ── Language Distribution ──
        if (languageData && languageData.length > 0) {
            const colors = ['#3b82f6', '#ef4444', '#eab308', '#22c55e', '#a855f7', '#f97316', '#06b6d4', '#ec4899'];
            new Chart(document.getElementById('langChart'), {
                type: 'doughnut',
                data: {
                    labels: languageData.map(d => d.language),
                    datasets: [{
                        data: languageData.map(d => d.errors + d.warnings + d.info),
                        backgroundColor: languageData.map((_, i) => colors[i % colors.length]),
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { position: 'right', labels: { color: '#e2e8f0' } }
                    }
                }
            });
        }

        // ── File Results Table ──
        if (latestReport) {
            const tbody = document.getElementById('file-results');
            (latestReport.results || []).forEach(r => {
                const tr = document.createElement('tr');
                tr.innerHTML = `<td>${r.file}</td><td>${r.language || '-'}</td>
                    <td>${r.errors || 0}</td><td>${r.warnings || 0}</td>
                    <td><span class="badge ${r.passed ? 'badge-pass' : 'badge-fail'}">${r.passed ? 'PASS' : 'FAIL'}</span></td>`;
                tbody.appendChild(tr);
            });
        }
    </script>
</body>
</html>"""
