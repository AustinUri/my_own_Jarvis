const node = id => document.getElementById(id);
const statusText = node('status');
const dialog = node('confirm');
let pending;

async function api(path, data) {
  const options = data === undefined ? {} : {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(data)
  };
  const response = await fetch('/api/' + path, {...options, cache: 'no-store'});
  const payload = await response.json();
  if (!response.ok) {
    const error = new Error(payload.error || 'Request unavailable.');
    error.status = response.status;
    throw error;
  }
  return payload;
}

function action(label, command, target = '') {
  const button = document.createElement('button');
  button.textContent = label;
  button.addEventListener('click', () => {
    pending = {action: command, target};
    node('intent').textContent = target ? label + ' · ' + target : label;
    node('action-error').textContent = '';
    node('step').reset();
    dialog.showModal();
  });
  return button;
}

function panel(title) {
  const article = document.createElement('article');
  const heading = document.createElement('h2');
  heading.textContent = title;
  article.append(heading);
  node('panels').append(article);
  return (label, ...buttons) => {
    const row = document.createElement('div');
    row.className = 'row';
    row.append(label, ...buttons);
    article.append(row);
  };
}

const time = seconds => new Date(seconds * 1000).toLocaleString();

async function refresh() {
  try {
    const data = await api('status');
    node('login').hidden = true;
    node('dashboard').hidden = false;
    node('panels').replaceChildren();
    statusText.textContent = `${data.name} · ${data.role}`;
    if (data.role === 'daily') {
      panel('Daily account')('Administration requires a separate account.');
      return;
    }
    const owner = data.role === 'owner';
    const automation = panel('Emergency stop');
    if (data.stopped) {
      automation('Cloud automation paused', ...(owner ? [action('Resume automation', 'resume')] : []));
    } else {
      automation('Cloud automation available', action('Pause automation', 'stop'));
    }
    const users = panel('Users');
    for (const user of data.users) {
      users(`${user.name} · ${user.role}${user.disabled ? ' · disabled' : ''}`,
        ...(owner && user.role !== 'owner'
          ? [user.disabled ? action('Enable', 'enable-user', user.name) : action('Disable', 'disable-user', user.name)]
          : []));
    }
    const devices = panel('Devices');
    if (!data.devices.length) devices('No paired devices recorded.');
    for (const device of data.devices) {
      devices(device.id + (device.revoked ? ' · revoked' : ''),
        ...(owner && !device.revoked ? [action('Revoke device', 'revoke-device', device.id)] : []));
    }
    const sessions = panel('Sessions');
    for (const session of data.sessions) {
      const label = session.id === data.session_id ? 'This session' : session.name;
      sessions(label + ' · ' + time(session.seen), action('Revoke session', 'revoke-session', session.id));
    }
    const budgets = panel('Budget');
    budgets('Additional spending ₪' + data.budgets.additional_spending_ils);
    budgets('Provider billing ' + data.budgets.provider_billing);
    const integrations = panel('Integrations');
    integrations('EspoCRM · ' + data.integrations.espocrm);
    integrations('Factories · ' + data.integrations.factories);
    integrations('PhoneBox commands · ' + data.integrations.phonebox_remote_commands);
    const approvals = panel('Approvals');
    if (!owner) approvals('Owner authorization required.');
    else if (!data.approvals.length) approvals('No pending requests.');
    for (const entry of data.approvals) {
      approvals(`${entry.business} · ${entry.website_run}`,
        action('Approve', 'approve', entry.id), action('Decline', 'decline', entry.id));
    }
    const learning = panel('Controlled learning');
    const experiment = data.learning;
    if (!experiment.enabled) learning('Learning is disabled.');
    else {
      learning(experiment.worker_authorized ? 'Windows learning worker ready' : experiment.worker_online
        ? 'Windows online · paired worker credential required for learning'
        : 'Windows offline · queued runs will wait');
      learning('Active version · ' + (experiment.active || 'Baseline'),
        ...(owner && experiment.active ? [action('Roll back', 'learning-rollback', experiment.active)] : []));
      if (owner) learning('Synthetic ledger experiments', action('Queue training', 'learning-train'),
        ...(experiment.active ? [action('Verify on new tasks', 'learning-verify')] : []));
      for (const job of experiment.jobs) {
        const report = job.evidence;
        const outcome = report.error || (report.candidate
          ? `Baseline ${report.baseline.join('/')} · candidate ${report.candidate.join('/')} · ${report.tokens ?? 'unreported'} tokens`
          : '');
        learning([job.mode, job.state, outcome].filter(Boolean).join(' · '),
          ...(owner && job.state === 'awaiting-owner' ? [
            action('Approve version', 'learning-approve', job.id), action('Decline', 'learning-decline', job.id),
          ] : []));
      }
    }
    const logs = panel('Audit log');
    for (const entry of data.audit) logs(`${time(entry.at)} · ${entry.actor} · ${entry.event} ${entry.target}`);
  } catch (error) {
    node('panels').replaceChildren();
    node('dashboard').hidden = true;
    node('login').hidden = error.status !== 401;
    statusText.textContent = error.message;
  }
}

node('login').addEventListener('submit', async event => {
  event.preventDefault();
  const data = {name: node('name').value, password: node('password').value, code: node('otp').value};
  node('password').value = '';
  node('otp').value = '';
  try {
    await api('login', data);
    await refresh();
  } catch (error) {
    statusText.textContent = error.message;
  }
});

node('step').addEventListener('submit', async event => {
  event.preventDefault();
  const code = node('fresh').value;
  node('fresh').value = '';
  const submit = event.submitter;
  submit.disabled = true;
  try {
    await api('action', {...pending, code});
    dialog.close();
    await refresh();
  } catch (error) {
    node('action-error').textContent = error.message;
  } finally {
    submit.disabled = false;
  }
});
node('cancel').addEventListener('click', () => dialog.close());
node('refresh').addEventListener('click', refresh);
node('logout').addEventListener('click', async () => {
  try {
    await api('logout', {});
    await refresh();
  } catch (error) {
    statusText.textContent = error.message;
  }
});
refresh();
