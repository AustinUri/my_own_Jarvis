const pages = {
  overview: ['Overview', 'סקירה', ''],
  conversation: ['Conversation', 'שיחה', 'Talk to JARVIS and run local workflows.'],
  business: ['Business Center', 'מרכז עסקי', 'Track leads, bookings and follow-ups in EspoCRM.'],
  factories: ['Factory Studio', 'סטודיו', 'Review production runs, assets and skills.'],
  calendar: ['Calendar', 'יומן', 'View your calendar and daily briefing.'],
  phone: ['Phone & devices', 'טלפון ומכשירים', 'Manage your companion connection and call history.'],
  system: ['System & agents', 'מערכת וסוכנים', 'Check runtime services, resources and agent activity.'],
  tools: ['Tools', 'כלים', 'Open research, coding and other JARVIS tools.'],
  settings: ['Settings', 'הגדרות', 'Configure the assistant and its local connections.'],
  'command-center': ['Command Center', 'מרכז פיקוד', '']
}
const subtitles = {
  conversation: 'שוחחו עם ג׳ארוויס והפעילו תהליכים מקומיים.',
  business: 'מעקב אחר פניות, פגישות ומשימות המשך ב־EspoCRM.',
  factories: 'עיינו בהרצות, בתוצרים ובמיומנויות.',
  calendar: 'צפו ביומן ובתדריך היומי.',
  phone: 'נהלו את חיבור הטלפון וצפו בהיסטוריית השיחות.',
  system: 'בדקו שירותים, משאבים ופעילות סוכנים.',
  tools: 'פתחו כלי מחקר, תכנות וכלי עזר נוספים.',
  settings: 'הגדירו את העוזר ואת החיבורים המקומיים שלו.'
}
const sections = {
  conversation: ['conversation'],
  business: ['business'],
  factories: ['skills'],
  calendar: ['calendar', 'briefing', 'weather'],
  phone: ['phone', 'calls'],
  system: ['services', 'system', 'agentmesh', 'activity', 'context', 'orb'],
  tools: ['sources', 'coding', 'engineering', 'camera', 'sports', 'learning'],
  settings: ['settings']
}
const panelNames = {
  skills: 'מיומנויות ופעילות', calendar: 'יומן', briefing: 'תדריך', weather: 'מזג אוויר',
  phone: 'חיבור טלפון', calls: 'היסטוריית שיחות', services: 'שירותים', system: 'משאבים',
  agentmesh: 'סוכנים', activity: 'פעילות', context: 'הקשר', orb: 'ליבת ג׳ארוויס',
  sources: 'מקורות', coding: 'תכנות', engineering: 'הנדסה', camera: 'מצלמה', sports: 'ספורט', learning: 'פורמולה 1'
}
const groups = [
  ['Workspace', 'סביבת עבודה', ['overview', 'conversation', 'business', 'factories']],
  ['Operations', 'תפעול', ['calendar', 'phone', 'system', 'tools']]
]

export function makeUnifiedUI({ app, state, widgets, panel, renderAll, send, palette, esc }) {
  const root = document.documentElement
  const params = new URLSearchParams(location.search)
  const desktop = window.jarvisDesktopChat === true
  let language = localStorage.getItem('jarvis.ui.language') === 'he' ? 'he' : 'en'
  let theme = localStorage.getItem('jarvis.ui.theme') === 'dark' ? 'dark' : 'light'
  let pageKey, draft = '', activePanel
  const by = selector => app.querySelector(selector)
  const words = (en, he) => language === 'he' ? he : en
  const label = page => pages[page][language === 'he' ? 1 : 0]
  const route = () => {
    const locationKey = desktop ? (history.state?.jarvisRoute || '') : location.hash.slice(1)
    const [key, tab] = locationKey.split('/')
    const name = Object.hasOwn(pages, key) ? key : (params.get('mode') === 'command' ? 'command-center' : 'overview')
    return { name, tab: sections[name]?.includes(tab) ? tab : sections[name]?.[0] }
  }
  const isCommand = () => route().name === 'command-center'
  const panelLabel = id => words(widgets[id], panelNames[id] || widgets[id])
  const link = (page, text = label(page)) => `<a data-route="${page}" href="#${page}">${esc(text)}</a>`
  const nav = names => names.map(name => link(name)).join('')

  function applyAppearance(mode) {
    root.dataset.uiMode = mode
    root.dataset.appearance = theme
    root.lang = mode === 'unified' ? language : 'en'
    root.dir = mode === 'unified' && language === 'he' ? 'rtl' : 'ltr'
  }

  function go(name, tab, focus = true) {
    const next = name + (tab ? '/' + tab : '')
    if (desktop) {
      // Private Conversation pins the native page to its exact launch URL.
      if (history.state?.jarvisRoute !== next) history.pushState({jarvisRoute: next}, '', location.href)
    } else if (location.hash !== '#' + next) history.pushState(null, '', '#' + next)
    renderAll()
    if (focus) by('#page-title')?.focus({ preventScroll: true })
  }

  function showPanel(id) {
    const group = Object.keys(sections).find(name => sections[name].includes(id))
    if (!group) return false
    go(group, sections[group].length > 1 ? id : '')
    return true
  }

  function shell() {
    app.innerHTML = `<div class="unified">
      <a class="u-skip" href="#workspace-main">${words('Skip to content', 'דלגו לתוכן')}</a>
      <aside class="u-sidebar" id="workspace-nav">
        <a class="u-brand" href="#overview" data-route="overview"><span class="u-mark" aria-hidden="true">J</span><span>JARVIS</span></a>
        <nav aria-label="${words('Main navigation', 'ניווט ראשי')}">
          ${groups.map(([en, he, names]) => `<div class="u-navgroup"><p>${words(en, he)}</p>${nav(names)}</div>`).join('')}
        </nav>
        <div class="u-sidebar-footer">${nav(['settings', 'command-center'])}</div>
      </aside>
      <div class="u-frame">
        <header class="u-top">
          <button type="button" class="u-menu" aria-controls="workspace-nav" aria-expanded="false">${words('Menu', 'תפריט')}</button>
          <div class="u-breadcrumb"><span>JARVIS</span><span aria-hidden="true">/</span><strong data-breadcrumb></strong></div>
          <div class="u-top-actions">
            <span class="u-status-dot" data-connection></span>
            <button type="button" data-language aria-label="${words('Switch to Hebrew', 'מעבר לאנגלית')}">${words('עברית', 'EN')}</button>
            <button type="button" data-theme-switch aria-label="${words('Switch color theme', 'החלפת ערכת נושא')}"></button>
          </div>
        </header>
        <main id="workspace-main" tabindex="-1" class="u-main"></main>
      </div>
    </div>`
    bindLinks(app)
    by('.u-skip').onclick = event => {
      event.preventDefault()
      by('#workspace-main').focus()
    }
    by('.u-menu').onclick = () => {
      const button = by('.u-menu')
      const expanded = button.getAttribute('aria-expanded') === 'true'
      button.setAttribute('aria-expanded', String(!expanded))
      by('.u-sidebar').classList.toggle('is-open', !expanded)
      if (!expanded) by('.u-sidebar [aria-current="page"], .u-sidebar [data-route]')?.focus()
    }
    by('[data-language]').onclick = () => {
      rememberDraft()
      language = words('he', 'en')
      localStorage.setItem('jarvis.ui.language', language)
      pageKey = undefined
      shell()
      renderAll()
      by('[data-language]')?.focus()
    }
    by('[data-theme-switch]').onclick = () => {
      theme = theme === 'dark' ? 'light' : 'dark'
      localStorage.setItem('jarvis.ui.theme', theme)
      applyAppearance('unified')
      status()
    }
  }

  function bindLinks(scope) {
    for (const anchor of scope.querySelectorAll('[data-route]')) {
      anchor.onclick = event => {
        if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return
        event.preventDefault()
        go(anchor.dataset.route, anchor.dataset.tab)
      }
    }
  }

  function status() {
    const connected = by('[data-connection]')
    if (!connected) return
    connected.textContent = state.connected ? words('Connected', 'מחובר') : words('Offline', 'לא מחובר')
    connected.dataset.online = String(state.connected)
    const appearance = by('[data-theme-switch]')
    appearance.textContent = theme === 'dark' ? words('Light', 'בהיר') : words('Dark', 'כהה')
    appearance.setAttribute('aria-pressed', String(theme === 'dark'))
    const model = by('[data-overview-model]')
    if (model) model.textContent = state.config?.ai_model_name || words('No model reported', 'לא דווח על מודל')
  }

  function activity() {
    const target = by('[data-overview-runs]')
    if (!target) return
    const runs = Array.isArray(state.skillActivity?.runs) ? state.skillActivity.runs.slice(0, 6) : []
    const statusLabels = { passed: words('Passed', 'הושלם'), running: words('Running', 'פועל'), failed: words('Failed', 'נכשל') }
    target.innerHTML = runs.length ? `<ol class="u-run-list">${runs.map(run => `<li>
      <div><strong>${esc(run.workflow.replaceAll('-', ' '))}</strong><small dir="ltr">${esc(run.id)}</small></div>
      <span data-run-state="${esc(run.status)}">${esc(statusLabels[run.status] || run.status)}</span>
    </li>`).join('')}</ol>` : `<p class="u-empty">${state.skillActivity?
      words('Workflow runs will appear here.', 'הרצות יופיעו כאן.'):
      words('Loading workflow activity…', 'טוען פעילות…')}</p>`
  }

  function overview(main) {
    const destinations = [
      ['business', words('Leads, bookings and follow-ups', 'פניות, פגישות ומשימות המשך')],
      ['factories', words('Websites, media, exports and workflow traces', 'אתרים, מדיה, יצוא ותיעוד הרצות')],
      ['phone', words('Companion status and call history', 'מצב הטלפון והיסטוריית שיחות')]
    ]
    main.innerHTML = `<section class="u-welcome">
      <div class="u-welcome-copy"><h1 id="page-title" tabindex="-1">JARVIS</h1>
      <p>${words('Talk to JARVIS, manage your business and review what’s running.', 'שוחחו עם ג׳ארוויס, נהלו את העסק ועקבו אחר תהליכים פעילים.')}</p>
      <div class="u-welcome-actions">${link('conversation', words('Open conversation', 'פתיחת שיחה'))}
        <button type="button" data-open-palette>${words('Command palette', 'לוח פקודות')} <kbd dir="ltr">Ctrl K</kbd></button></div></div>
      <div class="u-orbit" aria-hidden="true"><i></i><i></i><i></i><span>J</span></div>
    </section>
    <div class="u-overview-grid">
      <section class="u-block"><h2>${words('Workspaces', 'סביבות עבודה')}</h2>
        <ul class="u-destinations">${destinations.map(([key, info]) => `<li><a href="#${key}" data-route="${key}">
          <span><strong>${label(key)}</strong><small>${info}</small></span><span class="u-chevron" aria-hidden="true"></span>
        </a></li>`).join('')}</ul>
        <p class="u-model">${words('Configured model', 'מודל מוגדר')} <bdi data-overview-model></bdi></p>
      </section>
      <section class="u-block"><div class="u-block-title"><h2>${words('Recent workflow activity', 'פעילות אחרונה')}</h2>
        ${link('factories', words('View activity', 'כל הפעילות'))}</div><div data-overview-runs></div></section>
    </div>`
    by('[data-open-palette]').onclick = palette
    activity()
  }

  function rememberDraft() {
    const field = by('[data-workspace-panel="conversation"] .composer input')
    if (field) draft = field.value
  }

  function render() {
    applyAppearance('unified')
    const { name, tab } = route()
    document.title = 'JARVIS'
    if (!by('.unified')) {
      pageKey = undefined
      shell()
    }
    status()
    if (name + '/' + tab === pageKey) {
      activity()
      return
    }
    rememberDraft()
    pageKey = name + '/' + tab
    activePanel = tab
    by('.u-menu').setAttribute('aria-expanded', 'false')
    by('.u-sidebar').classList.remove('is-open')
    by('[data-breadcrumb]').textContent = label(name)
    for (const anchor of app.querySelectorAll('.u-sidebar [data-route]')) {
      if (anchor.dataset.route === name) anchor.setAttribute('aria-current', 'page')
      else anchor.removeAttribute('aria-current')
    }
    const main = by('#workspace-main')
    if (name === 'overview') overview(main)
    else {
      main.innerHTML = `<div class="u-page-heading">
        <h1 id="page-title" tabindex="-1">${label(name)}</h1><p>${words(pages[name][2], subtitles[name])}</p>
      </div>
      ${sections[name]?.length > 1 ? `<nav class="u-tabs" aria-label="${label(name)}">${sections[name].map(id =>
        `<a href="#${name}/${id}" data-route="${name}" data-tab="${id}" ${id === tab ? 'aria-current="page"' : ''}>${panelLabel(id)}</a>`).join('')}</nav>` : ''}
      <section class="u-panel" aria-label="${sections[name]?.length > 1 ? panelLabel(tab) : label(name)}" data-workspace-panel="${tab}"><div class="widget-body"></div></section>`
      panel(by('[data-workspace-panel]'), tab)
      const field = by('.composer input')
      if (field) field.value = draft
      if (state.connected && name === 'phone' && tab === 'phone') send('phone_status')
      if (state.connected && tab === 'calls') send('phone_call_history', { limit: 30 })
    }
    bindLinks(main)
    status()
  }

  function closeMenu() {
    if (!by('.u-sidebar.is-open')) return
    by('.u-sidebar').classList.remove('is-open')
    by('.u-menu').setAttribute('aria-expanded', 'false')
    by('.u-menu').focus()
  }
  return { render, isCommand, go, showPanel, activity, status, applyAppearance, closeMenu, rememberDraft,
    panel: () => activePanel, text: words, commands: () => Object.keys(pages).map(page =>
      ({label: label(page), run: () => go(page)})) }
}
