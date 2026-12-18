// Measure the decoded byte offsets of equally spaced points in a compressed Unity file.
// The browser sees decoded streams. This small lookup table avoids assuming a constant ratio.
const fs=require('node:fs'), zlib=require('node:zlib')
const file=process.argv[2],input=fs.readFileSync(file)
const decoder=file.endsWith('.br')?zlib.createBrotliDecompress():zlib.createGunzip()
const count=64, offsets=[0]
let decoded=0
decoder.on('data',chunk=>{decoded+=chunk.length})
decoder.on('error',error=>{console.error(error.message);process.exitCode=1})
decoder.on('end',()=>{offsets.push(decoded);process.stdout.write(JSON.stringify(offsets))})
function push(i){
 const from=Math.floor(i*input.length/count)
 if(i===count-1){decoder.end(input.subarray(from));return}
 decoder.write(input.subarray(from,Math.floor((i+1)*input.length/count)),()=>{
  offsets.push(decoded)
  push(i+1)
 })
}
push(0)
