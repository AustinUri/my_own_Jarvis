import { renderMarketplaceResearch } from './marketplace-research.js'
import { renderListingFactory, showListingPackage } from './listing-factory.js'

const esc = value => String(value ?? '').replace(/[&<>"']/g, ch =>
  ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'})[ch])
const number = minor => new Intl.NumberFormat(undefined,{style:'currency',currency:'ILS'}).format(minor/100)
const option = (value,label,selected) => `<option value="${esc(value)}" ${selected?'selected':''}>${esc(label)}</option>`

export async function renderCommerce(target,business,api) {
  const send = action => api({business:business.id,...action})
  const writable = business.role !== 'viewer'
  target.innerHTML = `<p>PRE_LAUNCH · Synthetic records only</p>
    <button type="button" data-marketplace-research>Marketplace research</button>
    <section data-marketplace-panel hidden></section>
    ${writable?'<button type="button" data-listing-factory>Listing Factory</button><section data-listing-panel hidden></section>':''}
    <details><summary>Product profitability</summary><div data-profit></div></details>
    <form class="commerce-filters"><label>Collection <select name="kind" disabled></select></label>
    <label>Search by name <input name="q" type="search" maxlength="100"></label>
    <label>Approval <select name="state"><option value="">Any status</option>
      ${['draft','pending','approved','rejected'].map(s=>option(s,s)).join('')}</select></label>
    <label>Stage <select name="stage"></select></label>
    <button disabled>Apply</button></form><p data-commerce-status role="status">Loading business operations…</p>
    <div data-list></div><div data-detail></div>`
  const find = selector => target.querySelector(selector)
  const filters = find('form')
  const status = find('[data-commerce-status]')
  const list = find('[data-list]')
  const detail = find('[data-detail]')
  let catalog, generation=0, offset=0
  find('[data-marketplace-research]').onclick=async event=>{
    const panel=find('[data-marketplace-panel]')
    panel.hidden=!panel.hidden
    event.target.setAttribute('aria-expanded',String(!panel.hidden))
    if(!panel.hidden && !panel.childNodes.length)await renderMarketplaceResearch(panel,send,writable)
  }
  const listingFactory=find('[data-listing-factory]')
  if(listingFactory)listingFactory.onclick=async()=>{
    const panel=find('[data-listing-panel]')
    panel.hidden=!panel.hidden
    listingFactory.setAttribute('aria-expanded',String(!panel.hidden))
    if(!panel.hidden&&!panel.childNodes.length)await renderListingFactory(panel,send,business.id)
  }

  async function summary() {
    catalog = await send({commerce:'overview'})
    find('[data-profit]').innerHTML = catalog.profitability.length ? `<div class="commerce-table"><table class="crm-table">
      <thead><tr><th>Product</th><th>Revenue</th><th>Expenses</th><th>Royalties</th><th>Fees</th><th>Refunds</th><th>Net</th></tr></thead>
      <tbody>${catalog.profitability.map(row=>`<tr><td>${esc(row.name)}</td>${['revenue','expense','royalty','fee','refund','net']
        .map(key=>`<td>${esc(number(row[key]))}</td>`).join('')}</tr>`).join('')}</tbody></table></div>` :
      '<p>No approved financial entries yet.</p>'
  }

  async function refresh() {
    const active=++generation
    const {kind,q,state,stage}=Object.fromEntries(new FormData(filters))
    detail.replaceChildren()
    list.replaceChildren()
    status.textContent='Loading business records…'
    try {
      const {records,next_offset}=await send({commerce_kind:kind,q,state,stage,offset})
      if(active!==generation)return
      status.textContent=''
      list.innerHTML=`${writable?'<button type="button" data-add>Add record</button>':''}
        ${records.length?`<div class="commerce-table"><table class="crm-table"><thead>
        <tr><th>Name</th><th>Stage</th><th>Approval</th></tr></thead><tbody>
        ${records.map((row,i)=>`<tr><td><button type="button" data-record="${i}">${esc(row.name)}</button></td>
          <td>${esc(row.stage||'—')}</td><td>${esc(row.state)}</td></tr>`).join('')}</tbody></table></div>`:'<p>No matching records.</p>'}
        ${offset?'<button type="button" data-page="-40">Previous</button>':''}
        ${next_offset!=null?'<button type="button" data-page="40">Next</button>':''}`
      if(find('[data-add]'))find('[data-add]').onclick=()=>edit(kind,{})
      list.querySelectorAll('[data-record]').forEach(b=>b.onclick=()=>show(kind,records[Number(b.dataset.record)]))
      list.querySelectorAll('[data-page]').forEach(b=>b.onclick=()=>{offset+=Number(b.dataset.page);refresh()})
    } catch(error) {if(active===generation)status.textContent=error.message}
  }

  async function show(kind,row) {
    const active=++generation
    const stages=catalog.collections[kind].stages
    const next=stages[stages.indexOf(row.stage)+1]
    const moves=writable&&row.state==='approved'&&kind!=='financial'&&row.stage!=='won'
      ? [next,kind==='opportunity'&&row.stage!=='lost'?'lost':null].filter(Boolean) : []
    const actions=writable&&row.state==='draft'?['submit']:business.role==='approver'&&row.state==='pending'?['approve','reject']:[]
    detail.innerHTML=`<h4>${esc(row.name)}</h4><p>${esc(row.notes)}</p>
      ${row.reference?`<p>Reference · ${esc(row.reference)}</p>`:''}${row.due?`<p>Due · ${esc(row.due)}</p>`:''}
      ${row.amount_minor!=null?`<p>${esc(number(row.amount_minor))}</p>`:''}
      ${writable&&!row.listing_factory&&['draft','rejected'].includes(row.state)?'<button type="button" data-edit>Edit draft</button>':''}
      ${actions.map(action=>`<button type="button" data-action="${action}">${action[0].toUpperCase()+action.slice(1)}</button>`).join('')}
      ${moves.map(stage=>`<button type="button" data-action="advance" data-stage="${esc(stage)}">Move to ${esc(stage)}</button>`).join('')}
      <div data-listing-package></div><dl data-related></dl><h5>Audit history</h5><ol data-history></ol>`
    if(find('[data-edit]'))find('[data-edit]').onclick=()=>edit(kind,row)
    detail.querySelectorAll('[data-action]').forEach(button=>button.onclick=async()=>{
      const {action,stage}=button.dataset
      button.disabled=true
      try {
        await send({commerce_id:row.id,transition:{action,version:row.version,...(stage?{stage}:{})}})
        await summary(); await refresh()
      } catch(error) {status.textContent=error.message;button.disabled=false}
    })
    try {
      if(row.listing_factory){
        const snapshot=await send({listing_details:row.id})
        if(active!==generation)return
        showListingPackage(find('[data-listing-package]'),snapshot,business.id,writable)
      }
      const {events}=await send({commerce_id:row.id})
      if(active!==generation)return
      find('[data-history]').innerHTML=events.map(event=>
        `<li>${esc(event.action)} · ${esc(event.device)} · ${esc(event.at)} UTC</li>`).join('')
      const relations=await Promise.all(Object.entries(row.links).map(async ([role,id])=>{
        const types=catalog.collections[kind].links
        return [role,(await candidates(types[role]||types['?'+role])).find(item=>item.id===id)?.name||id]
      }))
      if(active===generation)find('[data-related]').innerHTML=relations.map(([role,name])=>
        `<dt>${esc(role)}</dt><dd>${esc(name)}</dd>`).join('')
    } catch(error) {if(active===generation)status.textContent=error.message}
  }

  async function candidates(type) {
    const data=type==='Lead'||type==='Contact'
      ? await send({collection:type==='Lead'?'leads':'clients'}) : await send({commerce_kind:type})
    return data.records
  }

  async function edit(kind,row) {
    const active=++generation
    const {links,stages}=catalog.collections[kind]
    detail.textContent='Loading related records…'
    try {
      const choices=await Promise.all(Object.entries(links).map(async ([role,type])=>[role,await candidates(type)]))
      if(active!==generation)return
      detail.innerHTML=`<form class="settings"><label>Name <input name="name" required maxlength="100" value="${esc(row.name)}"></label>
        <label>Notes <textarea name="notes" maxlength="1500">${esc(row.notes)}</textarea></label>
        <label>Reference <input name="reference" maxlength="300" value="${esc(row.reference)}"></label>
        <label>Due date <input name="due" type="date" value="${esc(row.due)}"></label>
        ${stages.length?`<label>Stage <select name="stage">${stages.map(s=>option(s,s,s===row.stage)).join('')}</select></label>`:''}
        ${['financial','refund'].includes(kind)?`<label>Amount (ILS) <input name="amount" type="number" min=".01" max="1000000"
          step=".01" required value="${row.amount_minor==null?'':(row.amount_minor/100).toFixed(2)}"></label>`:''}
        ${choices.map(([role,records])=>{
          const key=role.replace(/^\?/,'')
          const selected=row.links?.[key]
          return `<label>${esc(key)} <select name="link-${esc(key)}" ${role[0]==='?'?'':'required'}>
            <option value="">Select record</option>
            ${selected&&!records.some(item=>item.id===selected)?option(selected,selected,true):''}
            ${records.map(item=>option(item.id,item.name,item.id===selected)).join('')}</select></label>`
        }).join('')}
        <button>Save draft</button><button type="button" data-cancel>Cancel</button></form>`
      const form=detail.querySelector('form')
      const requestId=crypto.randomUUID().replaceAll('-','')
      form.querySelector('[data-cancel]').onclick=()=>detail.replaceChildren()
      form.onsubmit=async event=>{
        event.preventDefault()
        const button=form.querySelector('button')
        if(button.disabled)return
        button.disabled=true
        const values=Object.fromEntries(new FormData(form))
        const record={name:values.name,notes:values.notes,reference:values.reference,due:values.due||null,
          stage:values.stage||'',links:Object.fromEntries(Object.entries(values)
            .filter(([key,value])=>key.startsWith('link-')&&value).map(([key,value])=>[key.slice(5),value]))}
        if(row.id)Object.assign(record,{id:row.id,version:row.version})
        else record.request_id=requestId
        if(values.amount)record.amount_minor=Math.round(Number(values.amount)*100)
        try {await send({commerce_kind:kind,record});await summary();await refresh()}
        catch(error) {status.textContent=error.message}
        finally {button.disabled=false}
      }
      form.elements.name.focus()
    } catch(error) {if(active===generation)status.textContent=error.message}
  }

  try {
    await summary()
    filters.elements.kind.innerHTML=Object.entries(catalog.collections).map(([kind,row])=>option(kind,row.label)).join('')
    filters.elements.kind.disabled=false
    filters.querySelector('button').disabled=false
    filters.onsubmit=event=>{event.preventDefault();offset=0;refresh()}
    const selectStage=()=>{
      const {stages}=catalog.collections[filters.elements.kind.value]
      filters.elements.stage.innerHTML=option('','Any stage')+stages.map(stage=>option(stage,stage)).join('')
    }
    filters.elements.kind.onchange=()=>{selectStage();offset=0;refresh()}
    selectStage()
    await refresh()
  } catch(error) {status.textContent=error.message}
}
