import test from 'node:test';
import assert from 'node:assert/strict';
import {distanceKm,matchProviders,demoProviders,demoJob,demoAdvance} from '../public/network.mjs';
import {regions} from '../public/engine.mjs';
test('provider directory filters source, region, radius and brand',()=>{
 const region=regions[0],p=demoProviders(region),e={region:region.id,lat:region.lat,lon:region.lon,source:'simulation',vehicleBrand:'Tata'};
 const m=matchProviders([...p,{...p[0],id:'real',source:'operator registry'}],e,50);
 assert.equal(m.length,p.length);assert.ok(m.find(x=>x.kind==='garage'&&x.brands.includes('Tata')).brandMatch);
 assert.equal(m.find(x=>x.kind==='garage'&&x.brands.includes('Hyundai')).brandMatch,false);
 assert.equal(matchProviders(p,{...e,source:'manual'}).length,0);
 assert.ok(distanceKm({lat:0,lon:0},{lat:0,lon:1})>111);
});
test('demo requires confirmation and enforces transition order',()=>{
 const p=demoProviders(regions[0])[0];assert.throws(()=>demoJob({status:'pending'},p));
 const j=demoJob({status:'confirmed',id:'abc'},p);assert.throws(()=>demoAdvance(j,'arrived'));
 assert.equal(demoAdvance(j,'acknowledged').status,'acknowledged');
});
