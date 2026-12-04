/**
 * SRE RAG Agent — Autonomous SRE Agent ESM Frontend Module (v4.1)
 * Handles live OODA reasoning streaming, ArgoCD Change Correlation badges,
 * HITL Approval workflow, and Continuous Post-Mortem export.
 */

import {
  fetchAPI,
  approveRemediation,
  rejectRemediation,
  generatePostmortem,
  getRecentArgoDeployments,
} from './api.js';

export function escapeHtml(value) {
  return String(value ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

export function initAgentUI() {
  const container = document.getElementById('agent-live-panel');
  if (!container) return;

  const btnDiagnose = document.getElementById('btn-agent-diagnose');
  const inputQuery = document.getElementById('agent-query-input');
  const streamTimeline = document.getElementById('agent-stream-timeline');
  const argoChangesBox = document.getElementById('agent-argocd-changes');
  const approvalBox = document.getElementById('agent-approval-box');
  const statusBadge = document.getElementById('agent-status-badge');

  let lastReport = null;
  let lastQuery = '';

  document.addEventListener('sre:agent_stream', (e) => {
    renderOODAStep(e.detail || {}, streamTimeline);
  });

  document.addEventListener('sre:argocd_deploy', (e) => {
    const deploy = e.detail || {};
    prependArgoChangeBadge(deploy, argoChangesBox);
  });

  document.addEventListener('sre:approval_update', (e) => {
    const update = e.detail || {};
    updateApprovalBanner(update, approvalBox, statusBadge);
  });

  if (argoChangesBox) {
    getRecentArgoDeployments('', 60)
      .then((res) => {
        const items = Array.isArray(res?.deployments) ? res.deployments : [];
        items.slice(0, 4).reverse().forEach((item) => prependArgoChangeBadge(item, argoChangesBox));
      })
      .catch(() => {
        // Optional warm-up; War Room works even without initial ArgoCD events
      });
  }

  if (btnDiagnose && inputQuery) {
    btnDiagnose.addEventListener('click', async () => {
      const query = inputQuery.value.trim() || 'Investigate active cluster health and anomalies';
      lastQuery = query;
      btnDiagnose.disabled = true;
      btnDiagnose.textContent = 'Investigando...';
      if (statusBadge) {
        statusBadge.textContent = 'Ciclo OODA em execução...';
      }

      if (streamTimeline) {
        streamTimeline.innerHTML =
          '<div style="color:#8b949e; padding:6px 0;">Iniciando ciclo OODA... Conectando à telemetria e ArgoCD...</div>';
      }
      if (approvalBox) {
        approvalBox.innerHTML = '';
      }

      try {
        const report = await fetchAPI('/api/v1/agent/diagnose', {
          method: 'POST',
          body: JSON.stringify({ query, auto_mitigate: false }),
        });
        lastReport = report;
        renderFinalReport(report, streamTimeline, argoChangesBox);
        renderApprovalControls(
          report,
          approvalBox,
          statusBadge,
          () => lastQuery || query,
          () => lastReport || report
        );
      } catch (err) {
        if (streamTimeline) {
          const errDiv = document.createElement('div');
          errDiv.style.cssText = 'color:#f85149; margin-top:6px; font-size:0.85rem;';
          errDiv.textContent = `Falha na investigação: ${err.message}`;
          streamTimeline.prepend(errDiv);
        }
        if (statusBadge) {
          statusBadge.textContent = 'Erro na investigação';
        }
      } finally {
        btnDiagnose.disabled = false;
        btnDiagnose.textContent = '🚀 Investigar (OODA)';
      }
    });
  }
}

function prependArgoChangeBadge(deploy, container) {
  if (!container || !deploy?.app_name) return;
  const badge = document.createElement('span');
  const health = String(deploy.health_status || 'Unknown');
  const isDegraded = health.toLowerCase() === 'degraded';
  badge.style.cssText = isDegraded
    ? 'background:rgba(248,81,73,0.16); color:#f85149; border:1px solid rgba(248,81,73,0.5); border-radius:6px; padding:3px 8px; font-size:0.78rem; font-family:monospace;'
    : 'background:rgba(56,189,248,0.14); color:#79c0ff; border:1px solid rgba(56,189,248,0.4); border-radius:6px; padding:3px 8px; font-size:0.78rem; font-family:monospace;';

  const app = escapeHtml(deploy.app_name);
  const rev = escapeHtml(deploy.revision || 'head');
  const ns = escapeHtml(deploy.namespace || 'default');
  badge.innerHTML = `🚀 <strong>${app}</strong> (${ns}) @ <code>${rev}</code> · ${escapeHtml(health)}`;
  container.prepend(badge);
  while (container.children.length > 5) {
    container.removeChild(container.lastChild);
  }
}

function renderOODAStep(payload, container) {
  if (!container) return;

  const phaseColors = {
    OBSERVE: '#38bdf8',
    ORIENT: '#a371f7',
    DECIDE: '#d29922',
    ACT: '#3fb950',
  };

  const phase = String(payload.phase || 'STEP').toUpperCase();
  const borderColor = phaseColors[phase] || '#8b949e';
  const card = document.createElement('div');
  card.style.cssText = `border-left:3px solid ${borderColor}; background:#0d1117; border-radius:4px; padding:8px 10px; margin-bottom:6px;`;
  card.innerHTML = `
    <div style="display:flex; align-items:center; gap:8px; margin-bottom:4px;">
      <span style="color:${borderColor}; font-weight:700; font-size:0.78rem;">${escapeHtml(phase)}</span>
      <span style="color:#8b949e; font-size:0.75rem;">${escapeHtml(new Date().toLocaleTimeString())}</span>
      ${payload.tool ? `<span style="margin-left:auto; background:#21262d; color:#c9d1d9; padding:1px 6px; border-radius:4px; font-size:0.74rem;">Tool: ${escapeHtml(payload.tool)}</span>` : ''}
    </div>
    <div style="color:#c9d1d9;">${escapeHtml(payload.thought || '')}</div>
  `;
  container.prepend(card);
}

function normalizeWhatWorked(value) {
  if (!value) return [];
  if (typeof value === 'string') {
    const trimmed = value.trim();
    return trimmed ? [{ title: 'Postmortem', summary: trimmed }] : [];
  }
  if (Array.isArray(value)) {
    return value
      .map((item) => {
        if (typeof item === 'string') {
          return item.trim() ? { title: 'Postmortem', summary: item.trim() } : null;
        }
        if (item && typeof item === 'object') {
          return {
            title: item.title || item.source || 'Postmortem',
            summary: item.summary || item.what_worked || '',
          };
        }
        return null;
      })
      .filter((item) => item && item.summary);
  }
  return [];
}

function renderFinalReport(report, container, argoChangesBox) {
  if (!container) return;

  const suspect = report?.suspected_change;
  if (suspect && argoChangesBox) {
    prependArgoChangeBadge(suspect, argoChangesBox);
  }

  const worked = normalizeWhatWorked(report?.what_worked_last_time);
  const workedHtml = worked.length
    ? `<div style="margin-top:6px; padding:6px 8px; background:rgba(56,189,248,0.08); border-left:3px solid #38bdf8; border-radius:4px;">
         <div style="color:#79c0ff; font-weight:700; margin-bottom:3px;">🧠 O que deu certo na última vez:</div>
         <ul style="margin:0; padding-left:18px; color:#c9d1d9;">
           ${worked.map((item) => `<li><strong>${escapeHtml(item.title)}:</strong> ${escapeHtml(item.summary)}</li>`).join('')}
         </ul>
       </div>`
    : '';

  const suspectHtml = suspect
    ? `<div style="margin-top:6px; padding:6px 8px; background:rgba(248,81,73,0.1); border-left:3px solid #f85149; border-radius:4px;">
         <div style="color:#ff7b72; font-weight:700;">🎯 ArgoCD Suspect Change (Score ${escapeHtml(suspect.correlation_score ?? report.correlation_score ?? '-')})</div>
         <div style="color:#c9d1d9; margin-top:2px;">
           App <code>${escapeHtml(suspect.app_name)}</code> · <code>${escapeHtml(suspect.previous_revision || 'N/A')}</code> → <code>${escapeHtml(suspect.revision || 'N/A')}</code>
         </div>
         ${suspect.diff_summary ? `<div style="color:#8b949e; margin-top:2px;">Diff: ${escapeHtml(suspect.diff_summary)}</div>` : ''}
         ${suspect.commit_message ? `<div style="color:#8b949e; margin-top:2px;">Commit: ${escapeHtml(suspect.commit_message)}</div>` : ''}
       </div>`
    : '';

  const summary = document.createElement('div');
  summary.style.cssText =
    'background:rgba(63,185,80,0.08); border:1px solid rgba(63,185,80,0.4); border-radius:6px; padding:10px 12px; margin-bottom:8px;';
  summary.innerHTML = `
    <div style="font-weight:700; color:#3fb950; margin-bottom:4px;">✅ Investigação OODA Concluída (${escapeHtml(report?.duration_seconds ?? '-')}s)</div>
    <div><strong>Causa Raiz:</strong> ${escapeHtml(report?.root_cause || 'Não identificada')}</div>
    <div style="margin-top:4px;"><strong>Recomendação:</strong> <code style="color:#79c0ff;">${escapeHtml(report?.remediation?.recommended_command || report?.remediation?.action || 'Conforme runbook')}</code></div>
    ${suspectHtml}
    ${workedHtml}
  `;
  container.prepend(summary);
}

function renderApprovalControls(report, approvalBox, statusBadge, getQuery, getReport) {
  if (!approvalBox) return;
  const rem = report?.remediation || {};
  const approvalId = rem.approval_id;
  if (!approvalId) {
    approvalBox.innerHTML = '';
    return;
  }

  if (statusBadge) {
    statusBadge.textContent = `Aguardando aprovação humana (${approvalId})`;
  }

  const commandText = rem.recommended_command || rem.action || 'kubectl get pods';
  approvalBox.innerHTML = `
    <div id="approval-card-${escapeHtml(approvalId)}" data-approval-id="${escapeHtml(approvalId)}" style="background:#0d1117; border:1px solid #d29922; border-radius:6px; padding:10px 12px;">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
        <div>
          <span style="color:#d29922; font-weight:700;">🛡️ HITL Approval Gate</span>
          <code style="margin-left:8px; color:#79c0ff;">${escapeHtml(approvalId)}</code>
          <span class="hitl-state" style="margin-left:8px; font-size:0.78rem; color:#d29922;">status: ${escapeHtml(rem.status || 'pending_approval')}</span>
        </div>
        <div style="display:flex; gap:8px; flex-wrap:wrap;">
          <button type="button" class="btn-hitl-approve" style="background:#238636; color:#fff; border:none; border-radius:6px; padding:5px 12px; font-weight:600; cursor:pointer;">Aprovar e Executar</button>
          <button type="button" class="btn-hitl-reject" style="background:#da3633; color:#fff; border:none; border-radius:6px; padding:5px 12px; font-weight:600; cursor:pointer;">Rejeitar</button>
          <button type="button" class="btn-export-postmortem" style="background:#1f6feb; color:#fff; border:none; border-radius:6px; padding:5px 12px; font-weight:600; cursor:pointer;">Exportar Postmortem</button>
        </div>
      </div>
      <div style="margin-top:6px; font-family:monospace; font-size:0.84rem; color:#c9d1d9;">
        Comando proposto: <code>${escapeHtml(commandText)}</code>
      </div>
      <div class="hitl-feedback" style="margin-top:6px; font-size:0.82rem; color:#8b949e;"></div>
    </div>
  `;

  const card = approvalBox.firstElementChild;
  const stateSpan = card.querySelector('.hitl-state');
  const feedbackEl = card.querySelector('.hitl-feedback');
  const btnApprove = card.querySelector('.btn-hitl-approve');
  const btnReject = card.querySelector('.btn-hitl-reject');
  const btnPostmortem = card.querySelector('.btn-export-postmortem');

  btnApprove.addEventListener('click', async () => {
    btnApprove.disabled = true;
    btnReject.disabled = true;
    try {
      const updated = await approveRemediation(approvalId, 'sre-oncall', 'Approved in War Room UI');
      stateSpan.textContent = `status: ${updated.status}`;
      stateSpan.style.color = '#3fb950';
      card.style.borderColor = '#3fb950';
      feedbackEl.textContent = `Mitigação aprovada e executada por ${updated.approved_by || updated.approver || 'sre-oncall'}.`;
      if (statusBadge) statusBadge.textContent = `Mitigação executada (${approvalId})`;
    } catch (err) {
      btnApprove.disabled = false;
      btnReject.disabled = false;
      feedbackEl.textContent = `Erro ao aprovar: ${err.message}`;
    }
  });

  btnReject.addEventListener('click', async () => {
    btnApprove.disabled = true;
    btnReject.disabled = true;
    try {
      const updated = await rejectRemediation(approvalId, 'sre-oncall', 'Rejected in War Room UI');
      stateSpan.textContent = `status: ${updated.status}`;
      stateSpan.style.color = '#f85149';
      card.style.borderColor = '#f85149';
      feedbackEl.textContent = `Mitigação rejeitada por ${updated.approved_by || updated.approver || 'sre-oncall'}.`;
      if (statusBadge) statusBadge.textContent = `Mitigação rejeitada (${approvalId})`;
    } catch (err) {
      btnApprove.disabled = false;
      btnReject.disabled = false;
      feedbackEl.textContent = `Erro ao rejeitar: ${err.message}`;
    }
  });

  btnPostmortem.addEventListener('click', async () => {
    btnPostmortem.disabled = true;
    try {
      const currentReport = getReport() || report;
      const pm = await generatePostmortem({
        title: `Postmortem - ${getQuery().slice(0, 64)}`,
        scenario_id: 'warroom-incident',
        root_cause: currentReport?.root_cause || 'Investigated in War Room',
        action_taken: commandText,
        mttr_seconds: Number(currentReport?.duration_seconds || 0),
        what_worked: normalizeWhatWorked(currentReport?.what_worked_last_time).map((w) => w.summary),
        write_to_disk: true,
      });
      feedbackEl.textContent = `Postmortem gerado (${pm.filename}) e re-indexado (${pm.reindexed_chunks} chunks no RAG Híbrido).`;
    } catch (err) {
      feedbackEl.textContent = `Erro ao exportar postmortem: ${err.message}`;
    } finally {
      btnPostmortem.disabled = false;
    }
  });
}

function updateApprovalBanner(update, approvalBox, statusBadge) {
  if (!approvalBox || !update?.approval_id) return;
  const card = approvalBox.querySelector(`[data-approval-id="${CSS.escape(String(update.approval_id))}"]`);
  if (!card) return;
  const stateSpan = card.querySelector('.hitl-state');
  if (stateSpan && update.status) {
    stateSpan.textContent = `status: ${update.status}`;
  }
  if (statusBadge && update.status) {
    statusBadge.textContent = `HITL ${update.approval_id}: ${update.status}`;
  }
}
