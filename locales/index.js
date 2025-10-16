const fs =require('fs');
const path=require('path');

const locales={};
const basePath= path.join(__dirname,'locales');

//loading all resource language
fs.readdirSync(basePath).forEach(lang=>{
    if(fs.lstatSync(path.join(basePath,lang)).isDirectory()){
        locales[lang]={};
    }
    fs.readdirSync(path.join(bathPath,lang)).forEach(file=>{
        if (file.endsWith('.json')){
            const category=path.baseName(file,'.json');
            locales[lang][category]=require(path.join(basePath,lang,file));
        }
    });
});
//merge
const deepMerge= (target,source)=>{
    Object.keys(source).forEach(key=>{
        if(typeof source[key]==='object'&& !Array.isArray(source[key])){
            target[key]=deepMerge(target[key]||{},source[key]);
        }else{
            target[key]=source[key];
        }
    });
    return target;
}

//localization language
class Localization{
    constructor(defaultLang='en') {
        this.defaultLang=defaultLang;
    }
    getTranslations(lang=this.defaultLang){
        const base=locales[this.defaultLang]||{};
        const target=locales[lang]||{};
        return deepMerge({...base},target);
    }
    t(keyPath,lang,params={}){
        const keys= keyPath.split('.');
        const translations=this.getTranslations(lang);

        let value= keys.reduce((acc,key)=>{
            return acc && acc[key];

        },translations);

        //Substition for parameters
        if(value && typeof value==='string'){
            Object.entries(params).forEach(([k,v])=>{
                value=value.replace(new RegExp(`{${k}}`, 'g'), v);
            });
        }
        return value|| keys.reduce((acc,key)=>{
            return acc&& acc[key];
        },locales[this.defaultLang])||keyPath;
    }
}

module.exports = (req,res, next)=>{
    const lang= req.query.lang||
                req.user?.language||
                req.acceptsLanguages(Localization.supportedLangs)||'en';
//translation
res.locals.t=(keyPath,params={})=>{
        return Localization.t(keyPath,lang,params);
};
//for current lanaguage
    res.locals.currentLang=lang;
    next();
}