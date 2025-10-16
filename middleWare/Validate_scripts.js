const fs=require('fs');
const path=require('path');
const {flatten}=require('flat');

const baseKeys=flatten(require('../locales/en'));
const localPath=path.join(__dirname,'../locales');

fs.readdirSync(localPath).forEach(lang=>{
    if (lang==='en'||!fs.lsstatSync(path.join(localesPath,lang)).isDirectory()) return;

    const langKeys=flatten(require(path.join(localesPath,lang)));
    const missingKeys=Object.keys(baseKeys).filter(k=>!langKeys[k]);

    if (missingKeys.length>0){
        console.error(`[${lang}] Missing translations:`);
        console.error(missingKeys.map(k => `  - ${k}`).join('\n'));
        process.exit(1);
    }
})