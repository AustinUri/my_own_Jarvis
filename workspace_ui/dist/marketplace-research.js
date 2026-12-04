const esc = value => String(value ?? '').replace(/[&<>"']/g, ch =>
  ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'})[ch])
const labels = {
  price:'Unit sale price', fx_to_ils:'ILS per currency unit', monthly_units:'Estimated monthly units',
  platform_rate:'Platform fee (%)', platform_fixed:'Fixed platform fee per sale', royalty_rate:'Royalty share (%)',
  royalty_cost:'Printing or royalty deduction per sale', product_cost:'Product cost per sale',
  fulfillment:'Fulfillment per sale', listing_and_other:'Listing and other costs per sale',
  advertising_per_sale:'Advertising per sale',
  returns_reserve:'Returns reserve (%)', vat_in_price:'VAT included in price (%)',
  income_tax_reserve:'Income tax and social contributions reserve (%)', withholding:'Foreign withholding reserve (%)',
  monthly_fixed:'Monthly overhead', upfront:'Setup cash', initial_inventory:'Initial inventory units',
}
const rate = key => key.endsWith('_rate') || ['returns_reserve','vat_in_price','income_tax_reserve','withholding'].includes(key)
const major = new Intl.NumberFormat(undefined,{style:'currency',currency:'ILS'})
const activeId = () => crypto.randomUUID().replaceAll('-','')

export function scenarioFields(values) {
  return `<label>Scenario currency <select name="currency">
    ${['USD','ILS','EUR'].map(code=>`<option ${code===values.currency?'selected':''}>${code}</option>`).join('')}</select></label>
    ${Object.entries(labels).map(([key,label])=>`<label>${esc(label)} <input type="number" name="${key}"
      step="${key==='monthly_units'||key==='initial_inventory'?'1':rate(key)?'.01':'.0001'}"
      min="${key==='monthly_units'?'1':'0'}" ${rate(key)?'max="100"':''}
      ${['price','monthly_units','fx_to_ils'].includes(key)?'required':''}
      value="${values[key]==null?'':rate(key)?Number((Number(values[key])*100).toFixed(2)):esc(values[key])}"></label>`).join('')}`
}

export function scenarioValues(entries) {
  return Object.fromEntries([...entries].filter(([key,value])=>value!=='' || key==='royalty_rate').map(([key,value])=>[key,
    key==='monthly_units'||key==='initial_inventory'?Number(value):
    rate(key)?value===''?null:(Number(value)/100).toFixed(4):value]))
}

function sourceLink(url, label) {
  return url?`<a href="${esc(url)}" rel="noopener noreferrer" target="_blank">${esc(label)}</a>`:''
}

function mountDiscovery(host, options, send, writable) {
  host.innerHTML=`<h5>Discover opportunities</h5>
    <form data-discovery>
      <div class="commerce-filters">
        <label>Product niche <input name="query" maxlength="90" required></label>
        <label>Wikipedia article (optional) <input name="wiki_article" maxlength="100"></label>
        <label>POD format (optional) <input name="pod_format" maxlength="60" placeholder="e.g. tote bag"></label>
        <button>Research niche</button>
      </div>
      <p>Use public keywords. They are sent to the selected public data sources. Results stay in PRE_LAUNCH.</p>
      <details><summary>Financial scenarios and collected evidence</summary>
        <p>Set assumptions separately for each marketplace. Scenarios without assumptions stay unranked.</p>
        <div data-offers></div><button type="button" data-add-offer>Add financial scenario</button>
        <p>Optional evidence collected through a permitted marketplace tool or supplier channel.</p>
        <label>Marketplace observations (JSON) <textarea name="observations" rows="3" maxlength="4500"
          placeholder='[{"channel":"ebay","metric":"comparable-listings","count":12,"observed_on":"YYYY-MM-DD","url":"https://www.ebay.com/..."}]'></textarea></label>
        <label>Supplier leads (JSON) <textarea name="suppliers" rows="3" maxlength="4000"
          placeholder='[{"name":"Supplier","product":"Product","reviewed_on":"YYYY-MM-DD","catalog":"https://supplier.example/catalog"}]'></textarea></label>
      </details>
    </form><p data-discovery-status role="status"></p><div data-discovery-results></div>`
  const form=host.querySelector('[data-discovery]')
  const offers=host.querySelector('[data-offers]')
  const add=host.querySelector('[data-add-offer]')
  const status=host.querySelector('[data-discovery-status]')
  const results=host.querySelector('[data-discovery-results]')
  add.onclick=()=>{
    if(offers.children.length>=options.length)return
    const row=document.createElement('fieldset')
    row.innerHTML=`<legend>Financial scenario</legend><label>Model and marketplace <select data-option>
      ${options.map((option,index)=>`<option value="${index}">${esc(option.label)}</option>`).join('')}</select></label>
      <div class="commerce-filters">${scenarioFields({currency:'USD'})}</div><button type="button" data-remove>Remove</button>`
    row.querySelector('[data-remove]').onclick=()=>row.remove()
    offers.append(row)
    row.querySelector('select').focus()
  }
  form.onsubmit=async event=>{
    event.preventDefault()
    const submit=form.querySelector('button')
    submit.disabled=true
    status.textContent='Checking public evidence…'
    results.replaceChildren()
    try {
      const fields=new FormData(form)
      const optional=name=>String(fields.get(name)||'').trim()||null
      const scenarios=[...offers.children].map(row=>{
        const {model,channel}=options[Number(row.querySelector('[data-option]').value)]
        const scenario=scenarioValues([...row.querySelectorAll('[name]')].map(input=>[input.name,input.value]))
        return {model,channel,scenario}
      })
      const report=await send({marketplace_discovery:{query:optional('query'),wiki_article:optional('wiki_article'),
        pod_format:optional('pod_format'),offers:scenarios,observations:JSON.parse(optional('observations')||'[]'),
        suppliers:JSON.parse(optional('suppliers')||'[]')}})
      status.textContent=`Research completed for ${report.query} · ${new Date(report.observed_at).toLocaleString()}`
      const {topic,books,pod,ebay,apple_books:apple}=report.evidence
      results.innerHTML=`<p>${esc(report.ranking)}</p><h6>Evidence</h6><ul>
        <li>Wikipedia topic views (30 days): ${esc(topic.views_30d??'unavailable')} ${sourceLink(topic.source,'source')}
        ${topic.through?` · through ${esc(topic.through)}`:''}</li>
        <li>Open Library titles: ${esc(books.count??'unavailable')} ${sourceLink(books.source,'search')}
        ${books.titles?.slice(0,3).map(entry=>sourceLink(entry.url,entry.name)).join(' · ')??''}</li>
        <li>Apple Books US sampled matches: ${esc(apple.sample_count??apple.status)} ${sourceLink(apple.source,'source')}
        ${apple.listings?.slice(0,3).map(entry=>sourceLink(entry.url,`${entry.name} (${entry.price??'price unavailable'} ${entry.currency??''})`)).join(' · ')??''}
        · Asking prices only</li>
        <li>eBay US active listings: ${esc(ebay.count??ebay.status)}
        ${ebay.listings?.slice(0,3).map(entry=>sourceLink(entry.url,`${entry.name} (${entry.price??'price unavailable'} ${entry.currency??''})`)).join(' · ')??''}</li>
        <li>POD supplier: ${pod.product?`${sourceLink(pod.source,pod.product)} · ${esc(pod.confidence)}
          · Base price from ${esc(pod.base_price_min??'unavailable')} ${esc(pod.currency??'')} · ${esc(pod.limit)}`:
          esc(pod.status)}</li>
        ${report.supplier_leads.map(item=>`<li>${sourceLink(item.catalog,item.name)} · ${esc(item.product)} ·
          ${esc(item.freshness)} · ${esc(item.confidence)}</li>`).join('')}</ul>
        <h6>Opportunities</h6>${report.opportunities.map((item,i)=>`<details>
          <summary>${esc(item.name)} · ${esc(item.marketplace)} · ${item.score??'Unranked'}</summary>
          <p>Legal risk ${item.legal_risk}/5 · Listings ${item.competition??'unavailable'} (${esc(item.competition_source)})
          · Reported 30-day sales ${item.reported_sales_30d??'unavailable'}</p>
          ${item.estimate?`<p>After reserves ${esc(major.format(item.estimate.ils.monthly_cash_after_reserves))}/month
          · Startup ${esc(major.format(item.estimate.ils.startup_cash))}</p>`:''}
          ${item.financial_warning?`<p>${esc(item.financial_warning)}</p>`:''}
          ${item.sourcing_gate?`<p>${esc(item.sourcing_gate)}</p>`:''}
          <p>${sourceLink(item.reference,'Search marketplace')} ·
          ${item.policies.map((policy,i)=>sourceLink(policy.url,`Policy ${i+1}`)).join(' · ')}</p>
          ${writable?`<button type="button" data-save-discovery="${i}">Save as research draft</button>`:''}
          </details>`).join('')}`
      results.querySelectorAll('[data-save-discovery]').forEach(button=>{
        const item=report.opportunities[Number(button.dataset.saveDiscovery)]
        const request_id=activeId()
        button.onclick=async()=>{
          button.disabled=true
          try {
            const saved=await send({commerce_kind:'research',record:{...item.research_draft,request_id}})
            status.textContent='Saved research draft · '+saved.name
          } catch(error) {
            status.textContent=error.message
            button.disabled=false
          }
        }
      })
    } catch(error) {
      status.textContent=error instanceof SyntaxError?'Check the JSON for observations or supplier leads.':error.message
    } finally {
      submit.disabled=false
    }
  }
}

export async function renderMarketplaceResearch(target,send,writable) {
  target.innerHTML='<h4>Marketplace research</h4><p role="status">Loading evidence…</p>'
  const status=target.querySelector('[role=status]')
  try {
    const report=await send({marketplace:null})
    const source=id=>{
      const item=report.sources[id]
      return `<a href="${esc(item.url)}" rel="noopener noreferrer" target="_blank">${esc(new URL(item.url).hostname)}</a> · ${esc(item.note)}`
    }
    target.insertAdjacentHTML('beforeend',`<section data-discover-niche></section><h5>Reference studies</h5>
      <p>Evidence reviewed ${esc(report.checked_on)}. Scenario values are estimates. No private marketplace analytics were used.</p>
      <label>Ranked opportunity <select data-idea>${report.opportunities.map((item,i)=>
        `<option value="${i}">${i+1}. ${esc(item.name)} · ${esc(item.platform)}</option>`).join('')}</select></label>
      <div data-scenario></div>
      <details><summary>Osek Murshe registration and accounting checklist</summary>
      <p>${esc(report.legal.structure)}</p><ol>${report.legal.tasks.map((task,i)=>
        `<li>${esc(task.item)} ${source(task.source)} ${writable?`<button type="button" data-compliance="${i}">Save as compliance draft</button>`:''}</li>`).join('')}</ol></details>`)
    const select=target.querySelector('[data-idea]')
    if(report.discovery_options?.length){
      mountDiscovery(target.querySelector('[data-discover-niche]'),report.discovery_options,send,writable)
    }
    const panel=target.querySelector('[data-scenario]')
    let generation=0
    async function draw() {
      const active=++generation
      const item=report.opportunities[Number(select.value)]
      const defaults=item.estimate.scenario
      panel.innerHTML=`<p>Research score ${esc(item.score)} · Evidence ${esc(item.evidence_points)}/3 · Risk ${esc(item.risk)}/5</p>
        <p>${esc(item.signal)}</p><p>${esc(item.eligibility)}. ${esc(item.next_check)}</p>
        <details><summary>Evidence and policy sources</summary><ul>${item.sources.map(id=>`<li>${source(id)}</li>`).join('')}</ul></details>
        <form class="commerce-filters">${scenarioFields(defaults)}
          <button>Calculate</button></form><div data-results aria-live="polite"></div>`
      const form=panel.querySelector('form')
      const results=panel.querySelector('[data-results]')
      form.onsubmit=async event=>{
        event.preventDefault()
        const submit=form.querySelector('button')
        submit.disabled=true
        try {
          const scenario=scenarioValues(new FormData(form))
          const result=await send({marketplace:{opportunity:item.id,scenario}})
          if(active!==generation)return
          results.innerHTML=`<dl><dt>Contribution per sale</dt><dd>${esc(major.format(result.ils.contribution_per_unit))}</dd>
            <dt>Monthly after reserves</dt><dd>${esc(major.format(result.ils.monthly_cash_after_reserves))}</dd>
            <dt>Starting cash</dt><dd>${esc(major.format(result.ils.startup_cash))}</dd>
            <dt>Half volume before reserves</dt><dd>${esc(major.format(result.ils.monthly_half_volume_after_fixed))}</dd>
            <dt>Operating break-even units per month</dt><dd>${esc(result.break_even_units??'No positive unit contribution')}</dd>
            <dt>Break-even price after reserves</dt><dd>${esc(result.optimization?.break_even_price??'Unavailable')} ${esc(result.currency)}</dd>
            <dt>Minimum profitable price after reserves</dt><dd>${esc(result.optimization?.minimum_profitable_price??'Unavailable')} ${esc(result.currency)}</dd></dl>
            ${result.optimization?`<ul>${Object.entries(result.optimization.sensitivity).map(([key,value])=>
              `<li>${esc(labels[key])} +${esc(rate(key)?Number(value.increase)*100+' pp':value.increase+' '+result.currency)}:
              ${esc(value.monthly_cash_change)} ${esc(result.currency)} monthly change</li>`).join('')}</ul>`:''}
            ${result.optimization?.advisory.map(note=>`<p>${esc(note)}</p>`).join('')??''}
            ${writable?'<button type="button" data-save-study>Save as research draft</button>':''}`
          status.textContent='Estimate uses the supplied assumptions.'
          const button=results.querySelector('[data-save-study]')
          if(button){
            const id=activeId()
            button.onclick=async()=>{
              button.disabled=true
              try {const row=await send({commerce_kind:'research',record:{...result.research_draft,request_id:id}})
                status.textContent='Saved research draft · '+row.name}
              catch(error){status.textContent=error.message;button.disabled=false}
            }
          }
        } catch(error){if(active===generation)status.textContent=error.message}
        finally{submit.disabled=false}
      }
      form.requestSubmit()
    }
    target.querySelectorAll('[data-compliance]').forEach(button=>{
      const task=report.legal.tasks[Number(button.dataset.compliance)]
      const id=activeId()
      button.onclick=async()=>{
        button.disabled=true
        try {
          await send({commerce_kind:'compliance',record:{name:task.item.slice(0,100),notes:task.item,
            reference:report.sources[task.source].url,stage:'open',request_id:id}})
          status.textContent='Saved compliance draft.'
        } catch(error){status.textContent=error.message;button.disabled=false}
      }
    })
    select.onchange=draw
    await draw()
  } catch(error){status.textContent=error.message}
}
