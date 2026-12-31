import test from 'node:test';import assert from 'node:assert/strict';
import {speed,isOver,averageSpeed,makeCamera,regions,createEvent,transition,initialState,recordReading,csv} from '../public/engine.mjs';
test('global display units convert correctly',()=>{assert.equal(speed(100,'mph'),62);assert.equal(speed(100,'kmh'),100)});
test('speed boundary is candidate only',()=>{assert.equal(isOver(100,100),false);assert.equal(isOver(100.1,100),true);assert.equal(isOver(NaN,100),false)});
test('average calculation',()=>{assert.equal(averageSpeed([70,90,110]),90);assert.equal(averageSpeed([]),0)});
test('human approval gate',()=>{const e=createEvent({camera:makeCamera(regions[0],regions[0].corridors[0],0)});assert.throws(()=>transition(e,'Emergency coordination'));const c=transition(e,'confirm');const d=transition(c,'Emergency coordination');assert.equal(d.status,'confirmed');assert.ok(d.steps.includes('Emergency coordination'));assert.throws(()=>transition(d,'Emergency coordination'));assert.equal(transition(d,'close').status,'closed')});
test('dismissed case cannot be dispatched',()=>{const e=transition(createEvent({camera:makeCamera(regions[0],'Demo',0)}),'dismiss');assert.throws(()=>transition(e,'Insurance claim draft'))});
test('observations and export include source and threshold',()=>{const s=initialState(),c=makeCamera(regions[0],'Demo',0);const r=recordReading(s,c,120,1000);assert.equal(r.over,true);assert.equal(s.count,1);assert.match(csv([r]),/simulation/)});
