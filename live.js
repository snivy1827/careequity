const historyInit=init,historyChange=change,historyCounty=county,historyMethod=$('method').onclick
const keys=Object.keys(ledger).sort().reverse(), latest=keys[0],live=ledger[latest]
const modes=['historical','live','tracker']
let mode=modes.includes(location.hash.slice(1))?location.hash.slice(1):'historical'
document.querySelector('main').insertAdjacentHTML('afterbegin','<div id="modes"></div>')
document.querySelector('footer').insertAdjacentHTML('beforebegin','<section id="livePanel"></section>')
const sum=a=>a.reduce((x,y)=>x+y,0), num=v=>v.toLocaleString('en-US',{maximumFractionDigits:1})
const mae=(a,b)=>sum(a.map((x,i)=>Math.abs(x-b[i])))/a.length
const table=(titles,data)=>'<div class="scroller"><table><thead><tr>'+titles.map(x=>'<th>'+x+'</th>').join('')+'</tr></thead><tbody>'+data.map(row=>'<tr>'+row.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>'
const links=()=>'<a href="https://data.gov.tw/dataset/14584" target="_blank" rel="noopener">'+t('Taiwan CDC data','疾管署資料')+'</a><a href="https://github.com/snivy1827/careequity/actions/workflows/weekly.yml" target="_blank" rel="noopener">'+t('Update log','更新紀錄')+'</a><a href="https://github.com/snivy1827/careequity/blob/main/archive.json" target="_blank" rel="noopener">'+t('Forecast archive','預測存檔')+'</a><a href="https://snivy1827.github.io/careequity/source.json" target="_blank" rel="noopener">'+t('Latest data check','最新資料查核')+'</a><a href="https://github.com/aakhmetz/taiwan-cdc-vintages" target="_blank" rel="noopener">'+t('Community CDC archive','疾管署資料民間封存庫')+'</a>'
const issueDate=r=>r.issued.slice(0,16).replace('T',' ')+' UTC+8'
const detailsFor=i=>[name(i),num(live.baseline[i]),num(live.forecast[i]),num(live.median8[i]),live.low.includes(i)?t('Yes','是'):t('No','否'),live.teams[k][i]]
const titles=()=>[t('Region','縣市'),t('Last observed','最近實績'),t('Forecast','預測人次'),t('8-week median','八週中位數'),t('Lower supply','低床數組'),t('Teams','分配隊數')]
county=function(i){
 if(mode==='historical')return historyCounty(i)
 openInfo('<h2>'+name(i)+' · '+latest+'</h2><p>'+live.start+' – '+live.end+'</p>'+detailsFor(i).map((x,j)=>j?'<div class="line"><span>'+titles()[j]+'</span><b>'+x+'</b></div>':'').join(''))
}
function refreshLive(){
 const teams=live.teams[k],reserved=sum(live.low.map(i=>teams[i]))
 const overall=num(sum(live.forecast)),change=sum(live.forecast)-sum(live.baseline)
 $('count').textContent=k
 $('slider').value=k
 $('slider').style.background='linear-gradient(90deg,#74e1c8 '+k*10+'%,#436072 '+k*10+'%)'
 $('units').innerHTML=teams.slice(0,10).map((_,j)=>'<i class="'+(j<k?'on':'')+'">+</i>').join('')
 document.querySelectorAll('#ticks button').forEach(b=>b.setAttribute('aria-pressed',Number(b.dataset.n)===k))
 $('rule').textContent=t('At least '+k+' of 10 teams go to the six regions with fewer ER observation beds per person. Each team models 100 extra visits.','低床數六縣市至少分到 '+k+' 隊。每隊假設可支援 100 個額外急診人次。')
 $('compact').textContent=t('Lower supply group · ','低床數組 · ')+reserved+' / 10'
 $('metrics').innerHTML='<div><span>'+t('Forecast visits','預測總人次')+'</span><b>'+overall+'</b><small>'+(change>0?'+':'')+num(change)+t(' vs. ',' 相較 ')+live.through+'</small></div><div><span>'+t('Lower supply group','低床數組')+'</span><b>'+reserved+' / 10</b><small>'+t('Teams assigned','實際模擬分隊')+'</small></div>'
 $('bars').innerHTML=[[t('Lower supply · 6 regions','低床數組 · 6 縣市'),reserved,'#00877c'],[t('Other 13 regions','其他 13 縣市'),10-reserved,'#38587a']].map(([label,n,c])=>'<div class="barlabel"><span>'+label+'</span><b>'+n+'</b></div><div class="track"><div style="background:'+c+';width:'+n*10+'%"></div></div>').join('')
 $('note').textContent=t('The reserve changes team assignments only. Actual coverage and equity can be measured after observations arrive.','保留隊數只會改變模擬分配。當週實績公布後，才能評估覆蓋率和公平差距。')
 document.querySelectorAll('.place').forEach((g,i)=>{
  g.querySelector('path').style.fill=color(teams[i]?Math.min(100,20+teams[i]*8):0)
  g.querySelector('tspan').textContent=teams[i]+t(teams[i]===1?' team':' teams',' 隊')
  g.setAttribute('aria-label',name(i)+' '+g.querySelector('tspan').textContent)
 })
 $('livePanel').innerHTML='<h2>'+t('Regional forecast','各縣市預測')+'</h2><p>'+t('Forecast issued ','預測產生時間 ')+issueDate(live)+t('. Observed through ','，資料截至 ')+live.through+' · '+t('2024 bed & population data','2024 年床數與人口資料')+'</p>'+table(titles(),cities.map((_,i)=>detailsFor(i)))+links()
}
function tracker(){
 const scored=keys.filter(key=>ledger[key].actual)
 const avg=field=>scored.length?f(sum(scored.map(key=>mae(ledger[key][field],ledger[key].actual)))/scored.length):'—'
 $('livePanel').innerHTML='<div class="metrics"><div><span>'+t('AI error · visits','AI 平均誤差 · 人次')+'</span><b>'+avg('forecast')+'</b></div><div><span>'+t('Last value error · visits','沿用最近值誤差 · 人次')+'</span><b>'+avg('baseline')+'</b></div></div><p>'+t('Mean absolute error per region per week. ','每個縣市每週的平均絕對誤差。')+scored.length+' / '+keys.length+t(' weeks scored. Only forecasts saved before the target week count.',' 週已核對。只計入目標週開始前保存的預測。')+'</p>'+
 keys.map((key,j)=>{
 const r=ledger[key],a=r.actual
 return '<details '+(j?'':'open')+'><summary>'+key+' · '+r.start+' – '+r.end+' · <span class="badge">'+(a?t('Observed','已核對'):t('Awaiting CDC data','等待疾管署實績'))+'</span></summary><p>'+t('Issued ','預測產生 ')+issueDate(r)+' · '+t('Data through ','資料截至 ')+r.through+(a?' · MAE '+f(mae(r.forecast,a))+' · '+t('Observed ','核對於 ')+r.observed.slice(0,10):'')+'</p>'+table([t('Region','縣市'),t('Forecast','預測'),t('Observed','實績'),t('Absolute error','絕對誤差'),t('Last value','最近值')],cities.map((_,i)=>[name(i),num(r.forecast[i]),a?num(a[i]):'—',a?num(Math.abs(a[i]-r.forecast[i])):'—',num(r.baseline[i])]))+'</details>'
 }).join('')+links()
}
change=function(n){if(mode==='historical')return historyChange(n);k=Number(n);refreshLive()}
$('method').onclick=()=>{
 if(mode==='historical')return historyMethod()
 openInfo('<h2>'+t('Weekly forecast','每週預測')+'</h2><p>'+t('Every Wednesday at 09:17 Taiwan time, GitHub Actions checks the 19 regions and five age groups for the prior completed Sunday–Saturday week. Missing inputs block a new release. The next full week is two steps beyond the latest observation.','每週三台灣時間 09:17，GitHub Actions 檢查前一個完整週（日至六）19 縣市的五個年齡組。資料不足會停止發布。預測下一完整週，距離最近實績兩週。')+'</p><p>'+t('A direct two-week model uses 80 similar cases from 2016–23. The forecast is their median projected count. Teams maximize expected coverage across these scenarios, using the previous eight observed weeks as the baseline. The historical simulation uses a shorter horizon. Its accuracy does not apply here.','從 2016–2023 年找出 80 個相似案例，直接推估兩週後人次，取中位數。依情境預期可多涵蓋的增量逐隊分配，增量以最近八個已觀測週的中位數為基準。歷史回測的預測期較短，不能套用其準確度。')+'</p><p>'+t('First complete observations are frozen for scoring. Revisions may differ. The model uses 2024 bed ratios, excludes offshore counties and cannot measure unmet care or staffing. Codex assisted with implementation.','採首次取得的完整實績計分，後續修訂可能不同。沿用 2024 年床數人口比，排除離島三縣，無法衡量實際照護缺口與人力。程式由 Codex 協助開發。')+'</p>'+links())
}
init=function(){
 document.body.className=mode
 historyInit()
 $('modes').innerHTML=modes.map((m,i)=>'<button aria-pressed="'+(mode===m)+'" data-mode="'+m+'">'+t(['Historical Backtest','Live Forecast','Prediction Tracker'][i],['歷史回測','最新預測','預測追蹤'][i])+'</button>').join('')
 if(mode==='historical')return
 $('tag').textContent=t('Taiwan · Weekly forecast','台灣 · 每週預測')
 $('foot').textContent=t('Educational simulation only · Wednesday 09:17 Taiwan time · 19 regions · No individual data','教育模擬 · 每週三台灣時間 09:17 排程更新 · 19 縣市 · 不含個人資料')
 if(mode==='tracker'){
  $('heading').textContent=t('Prediction Tracker','預測追蹤')
  $('intro').textContent=t('Compare published forecasts against the first complete CDC counts. Missing outcomes stay blank.','將事先保存的預測與首次取得的疾管署完整數字對照。尚無實績時保留空白。')
  tracker();return
 }
 $('heading').textContent=t('Forecast for ','預測週次 ')+latest
 $('intro').textContent=live.start+' – '+live.end+' · '+t('Flu-like ER visits · Last observed week ','類流感急診人次 · 最近實績 ')+live.through
 if(Date.now()>Date.parse(live.start+'T00:00:00+08:00'))$('intro').textContent+=t(' · Target week has started. Check update log.',' · 目標週已開始，請查看更新紀錄。')
 $('maptitle').textContent=t('Team allocation','支援隊分配')
 document.querySelector('.legend').innerHTML='<small>'+t('Darker areas receive more teams. Select a region for its forecast.','顏色越深代表分配隊數越多，點選縣市查看預測。')+'</small>'
 refreshLive()
}
const oldDraw=draw
draw=function(){
 document.querySelector('.legend').innerHTML='<span>0%</span><i></i><span>100%</span><small id="legend"></small>'
 oldDraw()
}
$('modes').onclick=e=>{if(e.target.dataset.mode)location.hash=e.target.dataset.mode}
window.addEventListener('hashchange',()=>{mode=modes.includes(location.hash.slice(1))?location.hash.slice(1):'historical';init()})
