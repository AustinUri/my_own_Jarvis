import {scenarioFields, scenarioValues} from './marketplace-research.js'

const esc=value=>String(value??'').replace(/[&<>"']/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[ch])
const option=(value,label)=>`<option value="${esc(value)}">${esc(label)}</option>`
const platforms={'amazon-kdp':'Amazon KDP','amazon-seller':'Amazon Seller',ebay:'eBay',etsy:'Etsy',gumroad:'Gumroad'}
const displayPrice=new Intl.NumberFormat(undefined,{style:'currency',currency:'ILS'})

export function showListingPackage(panel,response,business,writable) {
  const {record,listing}=response
  const missing=listing.quality.missing_assets
  panel.innerHTML=`<h5>${esc(listing.platform_name)} listing preview</h5>
    <p>${esc(listing.title)}</p><pre class="crm-notes">${esc(listing.description)}</pre>
    <p>Keywords · ${esc(listing.keywords.join(', '))}</p>
    <p>Scenario cash after reserves ${esc(displayPrice.format(listing.pricing.ils.monthly_cash_after_reserves))}/month ·
    Startup ${esc(displayPrice.format(listing.pricing.ils.startup_cash))}</p>
    <p>${missing.length?'Missing assets · '+esc(missing.join(', ')):'Required asset roles present'}</p>
    <ul>${Object.entries(listing.asset_requirements).map(([role,requirement])=>
      `<li>${esc(role)} · ${esc(requirement)}</li>`).join('')}</ul>
    ${!listing.quality.positive_unit_contribution?'<p>Unit contribution must be positive before approval.</p>':''}
    ${!listing.quality.manual_rights_and_claims_checked?'<p>Manual facts and rights review pending.</p>':''}
    ${listing.ai.kdp_disclose_generated_content?'<p>Declare the AI-generated content in KDP Bookshelf.</p>':''}
    <p>${esc(listing.publishing.official_interface)}</p><p>${esc(listing.publishing.manual)}</p>
    <p>${esc(listing.publishing.manual_checklist)}</p>
    <details><summary>Policy evidence · ${esc(listing.policy_checked_on)}</summary><ul>
    ${listing.policy_sources.map(url=>`<li><a rel="noopener noreferrer" target="_blank" href="${esc(url)}">${esc(new URL(url).hostname)}</a></li>`).join('')}
    </ul></details>
    ${record.state==='approved'&&writable?'<button type="button" data-listing-export>Download approved handoff ZIP</button>':
      '<p>Export requires separate approval.</p>'}<p data-download-status role="status"></p>`
  const button=panel.querySelector('[data-listing-export]')
  if(!button)return
  const status=panel.querySelector('[data-download-status]')
  button.onclick=async()=>{
    button.disabled=true
    status.textContent='Verifying approved assets…'
    try {
      const download=await fetch('/api/management',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({business,listing_export:record.id})})
      if(!download.ok)throw new Error((await download.json()).error||'The approved package is unavailable.')
      const url=URL.createObjectURL(await download.blob())
      const link=document.createElement('a')
      link.href=url
      link.download='listing-'+record.id+'.zip'
      link.click()
      setTimeout(()=>URL.revokeObjectURL(url),1000)
      status.textContent='Export ready for internal handoff. Publication is disabled.'
    } catch(error) {status.textContent=error.message}
    finally {button.disabled=false}
  }
}

export async function renderListingFactory(panel,send,business) {
  panel.textContent='Loading listing records…'
  try {
    const lookups=['product','channel','license','research','contract','asset']
    const found=await Promise.all(lookups.map(kind=>send({commerce_kind:kind,...(kind==='research'?{}:{state:'approved'})})))
    const records=Object.fromEntries(lookups.map((kind,index)=>[kind,found[index].records]))
    const select=(name,label,choices,required=false)=>`<label>${esc(label)} <select name="${esc(name)}" ${required?'required':''}>
      <option value="">Select</option>${choices.map(row=>option(row.id,row.name)).join('')}</select></label>`
    panel.innerHTML=`<h4>Listing Factory</h4><p>Create a private draft from approved Business Operations records.</p>
      <form class="settings">
      <label>Marketplace <select name="platform">${Object.entries(platforms).map(([id,name])=>option(id,name)).join('')}</select></label>
      ${select('product','Product',records.product,true)}
      ${select('channel','Marketplace channel',records.channel,true)}
      ${select('commercial_license','Commercial license',records.license,true)}
      ${select('research','Marketplace research draft',records.research)}
      ${select('supplier_contract','Supplier agreement',records.contract)}
      <label>Format <select name="format">${['ebook','paperback','digital','physical'].map(x=>option(x,x)).join('')}</select></label>
      <label>Sourcing <select name="source">${['original','owned-stock','wholesale','dropshipping','production-partner'].map(x=>option(x,x)).join('')}</select></label>
      <label>Category <input name="category" required maxlength="90"></label>
      <label>Customer-facing facts <textarea name="summary" required minlength="24" maxlength="1000"></textarea></label>
      <label>Specifications (one per line) <textarea name="specifications" maxlength="1200"></textarea></label>
      <label>Keyword phrases (one per line) <textarea name="keyword_seeds" maxlength="850"></textarea></label>
      <label>Author or brand <input name="creator_or_brand" maxlength="80"></label>
      <label>SKU <input name="sku" maxlength="50"></label>
      <label>Condition <select name="condition">${['not-applicable','new','used'].map(x=>option(x,x)).join('')}</select></label>
      <label>Dispatch location <input name="dispatch_from" maxlength="70"></label>
      <fieldset><legend>Asset roles</legend>${['cover','manuscript','image','download'].map(
        role=>select('asset-'+role,role,records.asset)).join('')}</fieldset>
      <fieldset><legend>Product content provenance</legend>
      ${['text','images','translations'].map(type=>`<label><input type="checkbox" name="ai_generated" value="${type}"> AI-generated ${type}</label>`).join('')}
      <label><input type="checkbox" name="ai_assisted"> AI assistance used</label>
      <label><input type="checkbox" name="facts_and_rights_reviewed"> Facts, commercial rights and platform eligibility reviewed</label>
      </fieldset>
      <fieldset data-listing-scenario><legend>Financial assumptions</legend><div class="commerce-filters">${scenarioFields({currency:'USD'})}</div></fieldset>
      <button>Create listing draft</button></form><p data-listing-status role="status"></p><div data-listing-preview></div>`
    const form=panel.querySelector('form')
    const status=panel.querySelector('[data-listing-status]')
    const preview=panel.querySelector('[data-listing-preview]')
    let identity='', requestId=''
    form.onsubmit=async event=>{
      event.preventDefault()
      const submit=form.querySelector('button')
      submit.disabled=true
      try {
        const values=new FormData(form)
        const plain=Object.fromEntries(['platform','product','channel','commercial_license','format','source','category',
          'summary','creator_or_brand','sku','condition','dispatch_from'].map(key=>[key,values.get(key)]))
        const body={...plain,research:values.get('research')||null,supplier_contract:values.get('supplier_contract')||null,
          specifications:values.get('specifications').split('\n').map(s=>s.trim()).filter(Boolean),
          keyword_seeds:values.get('keyword_seeds').split('\n').map(s=>s.trim()).filter(Boolean),
          ai_generated:values.getAll('ai_generated'),ai_assisted:values.has('ai_assisted'),
          facts_and_rights_reviewed:values.has('facts_and_rights_reviewed'),
          assets:['cover','manuscript','image','download'].filter(role=>values.get('asset-'+role))
            .map(role=>({role,record:values.get('asset-'+role)})),
          scenario:scenarioValues([...form.querySelectorAll('[data-listing-scenario] [name]')].map(el=>[el.name,el.value]))}
        const current=JSON.stringify(body)
        if(current!==identity){requestId=crypto.randomUUID().replaceAll('-','');identity=current}
        const created=await send({listing_factory:{...body,request_id:requestId}})
        showListingPackage(preview,created,business,true)
        status.textContent='Draft saved. Open the Listings collection to submit it for review.'
      } catch(error) {status.textContent=error.message}
      finally {submit.disabled=false}
    }
  } catch(error) {panel.textContent=error.message}
}
