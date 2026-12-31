export const regions = [
 {id:'in-ts',name:'India · Telangana',country:'India',unit:'kmh',corridors:['NH-65 · Hyderabad–Vijayawada','ORR · Hyderabad','NH-44 · Medchal'],lat:17.38,lon:78.49,limit:100},
 {id:'in-mh',name:'India · Maharashtra',country:'India',unit:'kmh',corridors:['Mumbai–Pune corridor','NH-48 · Pune'],lat:19.08,lon:72.88,limit:100},
 {id:'in-ka',name:'India · Karnataka',country:'India',unit:'kmh',corridors:['Bengaluru–Mysuru corridor','NH-44 · Bengaluru'],lat:12.97,lon:77.59,limit:100},
 {id:'us',name:'United States',country:'United States',unit:'mph',corridors:['I-95 · Northeast corridor','I-5 · West Coast'],lat:40.7,lon:-74,limit:105},
 {id:'uk',name:'United Kingdom',country:'United Kingdom',unit:'mph',corridors:['M25 · London','M1 · Midlands'],lat:51.51,lon:-.13,limit:112},
 {id:'de',name:'Germany',country:'Germany',unit:'kmh',corridors:['A9 · Bavaria','A3 · Frankfurt'],lat:48.14,lon:11.58,limit:120},
 {id:'ae',name:'United Arab Emirates',country:'UAE',unit:'kmh',corridors:['E11 · Dubai–Abu Dhabi'],lat:25.2,lon:55.27,limit:120},
 {id:'sg',name:'Singapore',country:'Singapore',unit:'kmh',corridors:['PIE · Singapore'],lat:1.35,lon:103.82,limit:90},
 {id:'au',name:'Australia',country:'Australia',unit:'kmh',corridors:['M1 · Sydney'],lat:-33.87,lon:151.21,limit:100},
 {id:'br',name:'Brazil',country:'Brazil',unit:'kmh',corridors:['BR-116 · São Paulo'],lat:-23.55,lon:-46.63,limit:100},
 {id:'za',name:'South Africa',country:'South Africa',unit:'kmh',corridors:['N1 · Johannesburg'],lat:-26.2,lon:28.04,limit:120}
];
export const clamp=(v,min,max)=>Math.max(min,Math.min(max,v));
export const speed=(kmh,unit)=>Math.round(unit==='mph'?kmh/1.609344:kmh);
export const isOver=(kmh,limit,tolerance=0)=>Number.isFinite(kmh)&&kmh>limit+tolerance;
export const averageSpeed=values=>values.length?Math.round(values.reduce((a,b)=>a+b,0)/values.length):0;
export const makeCamera=(r,c,i)=>({id:`${r.id.toUpperCase()}-CAM-${String(i+1).padStart(2,'0')}`,region:r.id,corridor:c,label:['Eastbound · KM 24','Westbound · KM 31','Junction · KM 38','Toll approach · KM 42'][i],lat:r.lat+i*.012,lon:r.lon+i*.018,limit:r.limit,source:'simulation',online:true});
export const workflowNames=['Operator verification','Emergency coordination','Traffic police coordination','Vehicle recovery','Insurance claim draft'];
export function createEvent({camera,type='Suspected collision',severity='critical',kmh=null,source='simulation',vehicleBrand='',time=Date.now()}) {
 return {id:'INC-'+time.toString(36).toUpperCase()+'-'+Math.random().toString(36).slice(2,5).toUpperCase(),cameraId:camera.id,region:camera.region,corridor:camera.corridor,location:camera.label,lat:camera.lat,lon:camera.lon,locationSource:'simulated camera reference',vehicleBrand,type,severity,kmh,source,status:'pending',created:time,steps:[],timeline:[{at:time,text:'Candidate event recorded',actor:source==='simulation'?'Traffic simulation':'ATMS connector'}]};
}
export function transition(event,action,at=Date.now()){
 const e=structuredClone(event);const log=(text)=>e.timeline.push({at,text,actor:'Operator'});
 if(action==='confirm'&&e.status==='pending'){e.status='confirmed';e.steps=['Operator verification'];log('Incident confirmed by operator');}
 else if(action==='dismiss'&&e.status==='pending'){e.status='dismissed';log('Candidate dismissed');}
 else if(workflowNames.slice(1).includes(action)&&e.status==='confirmed'&&!e.steps.includes(action)){
   e.steps.push(action);log(action+(e.source==='simulation'?' · simulated handoff':' · internal draft only'));
 }else if(action==='close'&&e.status==='confirmed'){e.status='closed';log('Case closed');}
 else throw Error('Action is not permitted in current state');
 return e;
}
export function initialState(){return {region:'in-ts',corridor:regions[0].corridors[0],units:'auto',customRegions:[],limits:{},events:[],readings:[],audit:[],providers:[],jobs:[],count:0,paused:false};}
export function recordReading(state,camera,kmh,time=Date.now()){
 const reading={cameraId:camera.id,region:camera.region,corridor:camera.corridor,at:time,kmh:Math.round(kmh),limit:camera.limit,over:isOver(kmh,camera.limit),source:'simulation'};
 state.count++;state.readings=[reading,...state.readings].slice(0,1500);return reading;
}
export function csv(rows){const esc=v=>'"'+String(v??'').replace(/^[=+@-]/,"'$&").replaceAll('"','""')+'"';return ['Timestamp,Camera,Speed km/h,Configured limit km/h,Above limit,Source',...rows.map(r=>[new Date(r.at).toISOString(),r.cameraId,r.kmh,r.limit,r.over,r.source].map(esc).join(','))].join('\n');}
