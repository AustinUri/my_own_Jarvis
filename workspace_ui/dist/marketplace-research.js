const esc = value => String(value ?? '').replace(/[&<>"']/g, ch =>
  ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'})[ch])
const labels = {
  price:'Unit sale price', fx_to_ils:'ILS per currency unit', monthly_units:'Estimated monthly units',
  platform_rate:'Platform fee (%)', platform_fixed:'Fixed platform fee per sale', royalty_rate:'Royalty share (%)',
  royalty_cost:'Printing or royalty deduction per sale', product_cost:'Product cost per sale',
  fulfillment:'Fulfillment per sale', listing_and_other:'Listing and other costs per sale',
  returns_reserve:'Returns reserve (%)', vat_in_price:'VAT included in price (%)',
  income_tax_reserve:'Income tax and social contributions reserve (%)', withholding:'Foreign withholding reserve (%)',
  monthly_fixed:'Monthly overhead', upfront:'Setup cash', initial_inventory:'Initial inventory units',
}
const rate = key => key.endsWith('_rate') || ['returns_reserve','vat_in_price','income_tax_reserve','withholding'].includes(key)
const major = new Intl.NumberFormat(undefined,{style:'currency',currency:'ILS'})
const activeId = () => crypto.randomUUID().replaceAll('-','')

export async function renderMarketplaceResearch(target,send,writable) {
  target.innerHTML='<h4>Marketplace research</h4><p role="status">Loading evidence…</p>'
  const status=target.querySelector('[role=status]')
  try {
    const report=await send({marketplace:null})
    const source=id=>{
      const item=report.sources[id]
      return `<a href="${esc(item.url)}" rel="noopener noreferrer" target="_blank">${esc(new URL(item.url).hostname)}</a> · ${esc(item.note)}`
    }
    target.insertAdjacentHTML('beforeend',`<p>Evidence reviewed ${esc(report.checked_on)}. Scenario values are estimates. No private marketplace analytics were used.</p>
      <label>Ranked opportunity <select data-idea>${report.opportunities.map((item,i)=>
        `<option value="${i}">${i+1}. ${esc(item.name)} · ${esc(item.platform)}</option>`).join('')}</select></label>
      <div data-scenario></div>
      <details><summary>Osek Murshe registration and accounting checklist</summary>
      <p>${esc(report.legal.structure)}</p><ol>${report.legal.tasks.map((task,i)=>
        `<li>${esc(task.item)} ${source(task.source)} ${writable?`<button type="button" data-compliance="${i}">Save as compliance draft</button>`:''}</li>`).join('')}</ol></details>`)
    const select=target.querySelector('[data-idea]')
    const panel=target.querySelector('[data-scenario]')
    let generation=0
    async function draw() {
      const active=++generation
      const item=report.opportunities[Number(select.value)]
      const defaults=item.estimate.scenario
      panel.innerHTML=`<p>Research score ${esc(item.score)} · Evidence ${esc(item.evidence_points)}/3 · Risk ${esc(item.risk)}/5</p>
        <p>${esc(item.signal)}</p><p>${esc(item.eligibility)}. ${esc(item.next_check)}</p>
        <details><summary>Evidence and policy sources</summary><ul>${item.sources.map(id=>`<li>${source(id)}</li>`).join('')}</ul></details>
        <form class="commerce-filters"><label>Scenario currency <select name="currency">
          ${['USD','ILS','EUR'].map(code=>`<option ${code===defaults.currency?'selected':''}>${code}</option>`).join('')}</select></label>
          ${Object.entries(labels).map(([key,label])=>`<label>${esc(label)} <input type="number" name="${key}"
            step="${key==='monthly_units'||key==='initial_inventory'?'1':rate(key)?'.01':'.0001'}"
            min="${key==='monthly_units'?'1':'0'}" ${rate(key)?'max="100"':''} ${key==='royalty_rate'?'':'required'}
            value="${defaults[key]==null?'':rate(key)?Number((Number(defaults[key])*100).toFixed(2)):esc(defaults[key])}"></label>`).join('')}
          <button>Calculate</button></form><div data-results aria-live="polite"></div>`
      const form=panel.querySelector('form')
      const results=panel.querySelector('[data-results]')
      form.onsubmit=async event=>{
        event.preventDefault()
        const submit=form.querySelector('button')
        submit.disabled=true
        try {
          const scenario=Object.fromEntries([...new FormData(form)].map(([key,value])=>[key,
            key==='monthly_units'||key==='initial_inventory'?Number(value):
            rate(key)?value===''?null:(Number(value)/100).toFixed(4):value]))
          const result=await send({marketplace:{opportunity:item.id,scenario}})
          if(active!==generation)return
          results.innerHTML=`<dl><dt>Contribution per sale</dt><dd>${esc(major.format(result.ils.contribution_per_unit))}</dd>
            <dt>Monthly after reserves</dt><dd>${esc(major.format(result.ils.monthly_cash_after_reserves))}</dd>
            <dt>Starting cash</dt><dd>${esc(major.format(result.ils.startup_cash))}</dd>
            <dt>Half volume before reserves</dt><dd>${esc(major.format(result.ils.monthly_half_volume_after_fixed))}</dd>
            <dt>Operating break-even units per month</dt><dd>${esc(result.break_even_units??'No positive unit contribution')}</dd></dl>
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
