import {interpret} from './assistant.js'
import assert from 'node:assert/strict'
for(const s of ['300 meals, 2 vans, ₹800 transport','300 meals, 2 gaadiyan, ₹800 delivery budget','३०० थाली, २ गाड़ियाँ, डिलीवरी ₹८००','३०० डबे, २ गाड्या, वाहतूक ₹८००']){
const x=await interpret(s,false);assert.deepEqual([x.meals,x.vans,x.transport],[300,2,800]);console.log(s,'OK')}
assert.equal((await interpret('Mere paas 300 meals hain, 2 gaadiyan hain aur ₹800 ka budget hai.',false)).unknown,800)
for(const invalid of ['5 vans','-10 meals','0 meals','12.5 meals','not 2 vans','hello'])await assert.rejects(interpret(invalid,false))
console.log('11 offline checks passed')
