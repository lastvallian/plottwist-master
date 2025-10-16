
const locales=require('../locales');
class Localization{
    static get supportedLangs(){
        return Object.keys(locales);
    }
    //format number and date
    formatNumber(num,lang){
        return new Intl.NumberFormat(lang).format(num);
    }
    formatDate(date,lang){
        return  new Intl.DateTimeFormat(lang,{
            year:'numeric',
            momth:'long',
            day:'numeric'
        }).format(date);
    }
    //plural processing
    plural(keyPath,count,lang){
        const rules={
            en: (n) => n === 1 ? 'one' : 'other',
            ru: (n) => n % 10 === 1 && n % 100 !== 11 ? 'one'
                : [2,3,4].includes(n % 10) ? 'few'
                    : 'other'
        }
    }
}

    //automatic supported Language


module.exports = (req,res,next)=>{
    const lang=req.query.lang||req.user?.language||
        req.acceptsLanguages(Localization.supportedLangs)||'en';
    //add translations
    res.locals.t=(keyPath,params={})=>{
        return Localization.t(keyPath,lang,params);
    };
    res.locals.currentLang=lang;
    next();
    }