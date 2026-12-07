import { renderCommerce } from './business-commerce.js'

const collections = ['leads', 'clients', 'meetings', 'services', 'quotes', 'website-requests']
const labels = {'website-requests':'Website requests', commerce:'Business operations', clients:'Customers'}
const escape = value => String(value ?? '').replace(/[&<>"']/g, char =>
  ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'})[char])

async function api(action) {
  const result = await fetch('/api/management', action ? {
    method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(action)
  } : undefined)
  const data = await result.json()
  if (!result.ok) throw new Error(data.error || 'Oracle request failed.')
  return data
}

export async function renderSharedCRM(target) {
  let businesses = [], id = '', collection = 'leads', sequence = 0
  target.innerHTML = '<h2>Shared Business Center</h2><p data-status role="status">Connecting to Oracle…</p><div data-controls></div><div data-content></div>'
  const find = selector => target.querySelector(selector)
  const status = find('[data-status]')
  const content = find('[data-content]')
  const controls = find('[data-controls]')
  const error = reason => {status.textContent = reason.message}

  async function refresh() {
    try {
      businesses = (await api()).businesses
      if (!businesses.some(row => row.id === id)) id = businesses[0]?.id || ''
      controls.innerHTML = businesses.length ? `<label>Business <select>${businesses.map(row =>
        `<option value="${escape(row.id)}" ${id===row.id?'selected':''}>${escape(row.name)}</option>`).join('')}</select></label>` : ''
      const selector = controls.querySelector('select')
      if (selector) selector.onchange = () => {id=selector.value;draw()}
      await draw()
    } catch (reason) {error(reason)}
  }

  async function draw() {
    const business = businesses.find(row => row.id === id)
    const generation = ++sequence
    if (!business) {status.textContent='No business workspace is assigned.';return}
    if (collection==='commerce' && !business.commerce_configured) collection='leads'
    const writable = business.role !== 'viewer'
    const logo = /^[A-Za-z0-9+/=]{1,64000}$/.test(business.logo || '') ?
      `<img alt="" width="48" height="48" src="data:image/png;base64,${business.logo}">` : ''
    status.textContent = business.crm_configured ? '' : 'Shared CRM is unavailable for this Oracle setup.'
    content.innerHTML = `${logo}<h3>${escape(business.name)}</h3>
      ${writable && business.crm_configured ? '<button type="button" data-edit-brand>Create or edit business profile</button>' : ''}
      <div class="crm-inline">${[...collections,...(business.commerce_configured?['commerce']:[])].map(kind =>
        `<button type="button" data-kind="${kind}" aria-pressed="${kind===collection}">${labels[kind] || kind}</button>`).join('')}</div>
      <div data-records></div><div data-editor></div>`
    content.querySelectorAll('[data-kind]').forEach(button => button.onclick=()=>{collection=button.dataset.kind;draw()})
    const brand=content.querySelector('[data-edit-brand]')
    if(brand)brand.onclick=()=>editor(business,'brand',{name:business.name})
    if(collection==='commerce'){
      status.textContent=''
      await renderCommerce(content.querySelector('[data-records]'),business,api)
      return
    }
    if(!business.crm_configured)return
    try {
      const {records}=await api({business:id,collection})
      if(sequence!==generation)return
      const panel=content.querySelector('[data-records]')
      const briefs=collection==='website-requests'
      panel.innerHTML=`${writable?`<button type="button" data-add-record>${briefs?'Create website request':'Add record'}</button>`:''}
        ${briefs?'<p>Request approval here. The Owner reviews submitted briefs in the private Admin Center.</p>':''}
        ${records.length?`<table class="crm-table"><thead><tr><th>Name</th><th>Status</th><th>Details</th></tr></thead><tbody>
        ${records.map((row,index)=>`<tr><td>${writable&&row.editable!==false?`<button data-record="${index}">${escape(row.name)}</button>`:escape(row.name)}</td>
          <td>${escape(briefs ? (row.approval || 'draft').replaceAll('-', ' ') : row.status || '—')}</td><td>${escape(row.date_start || row.notes || '—')}
          ${briefs?`<br><small>Reference ${escape(row.id)}</small>`:''}
          ${briefs&&writable&&row.editable?`<br><button type="button" data-submit-brief="${index}">Request approval</button>`:''}
          ${row.amount!=null?` · ${escape(row.amount)}`:''}
          ${row.email||row.phone?`<br><bdi>${escape([row.email,row.phone].filter(Boolean).join(' · '))}</bdi>`:''}</td></tr>`).join('')}</tbody></table>`:'<p>No records yet.</p>'}`
      const add=panel.querySelector('[data-add-record]')
      if(add)add.onclick=()=>editor(business,collection,{})
      panel.querySelectorAll('[data-record]').forEach(button=>button.onclick=()=>editor(business,collection,records[Number(button.dataset.record)]))
      panel.querySelectorAll('[data-submit-brief]').forEach(button=>button.onclick=async()=>{
        button.disabled=true
        try {
          await api({business:business.id,website_brief_submit:records[Number(button.dataset.submitBrief)].id})
          await draw()
        } catch(reason) {error(reason);button.disabled=false}
      })
    } catch (reason) {if(sequence===generation)error(reason)}
  }

  function editor(business,kind,row){
    const panel=content.querySelector('[data-editor]')
    panel.innerHTML=`<form class="settings"><label>Name <input name="name" required maxlength="100" value="${escape(row.name)}"></label>
      ${kind==='brand'?'<label>Replace logo (PNG, up to 48 KB) <input name="logo" type="file" accept="image/png"></label>':
        `<label>${kind==='website-requests'?'Website brief':'Notes'} <textarea name="notes" maxlength="1500">${escape(row.notes)}</textarea></label>
          ${['leads','clients','website-requests'].includes(kind)?`<label>Email <input type="email" name="email" maxlength="150" value="${escape(row.email)}"></label>
            <label>Phone <input type="tel" name="phone" maxlength="35" value="${escape(row.phone)}"></label>`:''}
          ${kind==='leads'?`<label>Status <select name="status">${['New','Assigned','In Process','Converted','Recycled','Dead'].map(text=>
            `<option ${row.status===text?'selected':''}>${text}</option>`).join('')}</select></label>`:''}
          ${kind==='meetings'?['start','end'].map(key=>`<label>${key} UTC <input type="datetime-local" name="date_${key}" required
            value="${escape(row['date_'+key]?.replace(' ','T')?.slice(0,16))}"></label>`).join(''):''}
          ${['quotes','services'].includes(kind)?`<label>Amount <input type="number" min="0" max="20000000" name="amount" value="${escape(row.amount)}"></label>`:''}`}
      <button class="primary">Save</button><button type="button" data-cancel>Cancel</button></form>`
    const form=panel.querySelector('form')
    form.querySelector('[data-cancel]').onclick=()=>panel.replaceChildren()
    form.onsubmit=async event=>{
      event.preventDefault()
      if(form.dataset.saving)return
      form.dataset.saving='true'
      const record=Object.fromEntries(new FormData(form))
      if(row.id)record.id=row.id
      try {
        if(kind==='brand'){
          const file=record.logo
          delete record.logo
          if(file.size){
            if(file.type!=='image/png'||file.size>48000)throw new Error('Choose a PNG logo up to 48 KB.')
            record.logo=btoa(String.fromCharCode(...new Uint8Array(await file.arrayBuffer())))
          }
        }
        if(kind==='meetings')for(const key of ['date_start','date_end'])record[key]=record[key].replace('T',' ')+':00'
        if('amount' in record)record.amount=record.amount===''?null:Number(record.amount)
        await api({business:business.id,collection:kind,record})
        await refresh()
      } catch (reason) {error(reason)}
      finally {delete form.dataset.saving}
    }
  }
  await refresh()
}

export async function openFactoryArtifact(target,business,artifact) {
  try {
    const data=await api({business,artifact})
    const url=URL.createObjectURL(new Blob([JSON.stringify(data.report,null,2)],{type:'application/json'}))
    const link=document.createElement('a')
    link.href=url
    link.download='website-check.json'
    link.textContent='Download website check report'
    const image=document.createElement('img')
    image.alt='Website check preview'
    image.width=200
    if(/^[A-Za-z0-9+/=]{1,64000}$/.test(data.preview))image.src='data:image/png;base64,'+data.preview
    target.replaceChildren(image,link)
    link.onclick=()=>setTimeout(()=>URL.revokeObjectURL(url),1000)
  } catch(reason) {target.textContent=reason.message}
}
