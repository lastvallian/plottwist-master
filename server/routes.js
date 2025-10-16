const express=require('express');
const router=express.Router();
router.get('/scenes/:id',async(req,res)=>{
    try{
        const scene= await SceneService.getScene(req.params.id);
        if(!scene){
            return res.status(404).json({
                success: false,
                error: res.locals.t('errors.scene_not_found', {
                    id: req.params.id
                })
            });
            //localization processing
            const localizedScene={
                ...scene.toObject(),
                description:res.locals.t(`scenes.${scene.id}.description`,{
                    characters:scene.characters.join(',')
                }),
                choices:scene.choices.map(choice=>({
                    ...choice,
                    text:res.locals.t(`choices.${choice.id}.text`)
                }))

        };
        res.json({
            success:true,
            data:{
                ...scene,
                description:res.locals.t(`scenes.${scene.id}.description`)
            }
        });
    }catch(err){
        res.status(404).json({
            success: false,
            error: res.locals.t('errors.api.scene_not_found', {
                id: req.params.id
            })
        });
    }
})