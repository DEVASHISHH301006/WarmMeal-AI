const cedar = require('@cedar-policy/cedar-wasm/nodejs')
const policy = require('fs').readFileSync('dispatch.cedar','utf8')
const context={current:true,assigned:365,remainingSites:0,minimumCentiC:6090,targetCentiC:6000,transportPaise:66921,capPaise:90000}
for(const patch of [{},{remainingSites:2},{minimumCentiC:5999},{transportPaise:90001},{current:false},{assigned:0}]){
 const answer=cedar.isAuthorized({principal:{type:'Role',id:'Dispatcher'},action:{type:'Action',id:'IssueManifest'},resource:{type:'Plan',id:'optimised'},context:{...context,...patch},policies:{staticPolicies:policy},entities:[]})
 require('assert').strictEqual(answer.response.decision,Object.keys(patch).length?'deny':'allow')
 console.log(patch,answer.response.decision)
}
