"""Run in the opened USCViterbi editor. Rebuilds the landmark material parents.
Run apply_landmark_materials.py before each FBX import and again after import.
"""
import unreal

LIB = unreal.MaterialEditingLibrary
FOLDER = "/Game/USC/Materials/Landmark"
MPC = "/Game/USC/Materials/MPC_Weather"
MP = unreal.MaterialProperty
TYPES = unreal.CustomMaterialOutputType


class Graph:
    def __init__(self, name, collection):
        path = FOLDER + "/" + name
        self.mat = unreal.load_asset(path) if unreal.EditorAssetLibrary.does_asset_exist(path) else unreal.AssetToolsHelpers.get_asset_tools().create_asset(name,FOLDER,unreal.Material,unreal.MaterialFactoryNew())
        if not isinstance(self.mat,unreal.Material):
            raise RuntimeError(path)
        LIB.delete_all_material_expressions(self.mat)
        self.row = 0
        self.inputs = {}
        self.collection = collection

    def node(self, typ, x, **props):
        node = LIB.create_material_expression(self.mat,typ,x,self.row*82)
        self.row += 1
        for key,value in props.items():
            node.set_editor_property(key,value)
        return node

    def param(self, key, val):
        if isinstance(val,tuple):
            self.inputs[key] = self.node(unreal.MaterialExpressionVectorParameter,-1250,parameter_name=key,default_value=unreal.LinearColor(*val,1.))
        else:
            self.inputs[key] = self.node(unreal.MaterialExpressionScalarParameter,-1250,parameter_name=key,default_value=float(val))

    def weather(self, name):
        self.inputs[name] = self.node(unreal.MaterialExpressionCollectionParameter,-1250,collection=self.collection,parameter_name=name)

    def output(self, prop, code, names, rgb=False):
        node = self.node(unreal.MaterialExpressionCustom,-370,description=prop,code=code,output_type=TYPES.CMOT_FLOAT3 if rgb else TYPES.CMOT_FLOAT1)
        pins=[]
        for key in names.split():
            pin=unreal.CustomInput()
            pin.set_editor_property("input_name",key)
            pins.append(pin)
        node.set_editor_property("inputs",pins)
        for key in names.split():
            if not LIB.connect_material_expressions(self.inputs[key],"",node,key):
                raise RuntimeError((prop,key))
        if not LIB.connect_material_property(node,"",getattr(MP,"MP_"+prop)):
            raise RuntimeError(prop)

    def finish(self):
        LIB.layout_material_expressions(self.mat)
        LIB.recompile_material(self.mat)
        if not unreal.EditorAssetLibrary.save_loaded_asset(self.mat,False):
            raise RuntimeError(self.mat.get_name())


WET = "float w=saturate(Wetness)*WetResponse*max(saturate(N.z),1-smoothstep(15,190,WP.z));\n"
GRID = """
float2 pos=float2(UV.x,1-UV.y);
float2 spacing=max(float2(MullionSpacingU,MullionSpacingV),0.12);
float2 cell=floor(pos/spacing);
float2 phase=frac(pos/spacing);
float2 edge=min(phase,1-phase)*spacing;
float2 aa=clamp(fwidth(pos),.0005,spacing*.35);
float2 clear=smoothstep(MullionWidth*.5-aa*.45,MullionWidth*.5+aa*.55,edge);
float pane=clear.x*clear.y;
float hash=frac(sin(dot(cell,float2(37.29,19.43)))*43758.5453);
"""
GRID_KEYS="UV MullionSpacingU MullionSpacingV MullionWidth"

def build(name,collection):
    g=Graph(name,collection)
    # Landmarks render as instanced static meshes, including temporary photographic material states.
    LIB.set_material_usage(g.mat,unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
    if name=="M_LmClearGlass":
        g.mat.set_editor_property("blend_mode",unreal.BlendMode.BLEND_TRANSLUCENT)
        g.mat.set_editor_property("two_sided",True)
        g.mat.set_editor_property("translucency_lighting_mode",unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    g.inputs['UV']=g.node(unreal.MaterialExpressionTextureCoordinate,-1250,coordinate_index=0)
    g.inputs['WP']=g.node(unreal.MaterialExpressionWorldPosition,-1250)
    g.inputs['N']=g.node(unreal.MaterialExpressionVertexNormalWS,-1250)
    g.weather('Wetness')
    for key,val in dict(Roughness=.5,Metallic=0.,WetResponse=.75).items():
        g.param(key,val)
    # Roughness is a property of the surface. It must not depend on the camera: a distance term here
    # showed up as blotches in grazing sun specular (2026-11-29).
    g.output("ROUGHNESS",WET+"return max(.045,Roughness*lerp(1,.46,w));","N WP Wetness WetResponse Roughness")
    g.output("METALLIC","return Metallic;","Metallic")
    if name=="M_LmClearGlass":
        g.param("GlassColor",(.33,.43,.45))
        g.param("GlassOpacity",.14)
        g.output("BASE_COLOR","return GlassColor.rgb;","GlassColor",True)
        g.output("OPACITY","return saturate(GlassOpacity);","GlassOpacity")
    elif name=="M_LmWater":
        g.mat.set_editor_property("blend_mode",unreal.BlendMode.BLEND_MASKED)
        g.weather("NightLights")
        g.weather("NightEmissiveScale")
        for key,val in dict(WaterColor=(.025,.055,.068),SprayNightOnly=0.,Underlight=(.08,.67,.71),UnderlightNits=4.5).items():
            g.param(key,val)
        g.output("BASE_COLOR","return WaterColor.rgb;","WaterColor",True)
        g.output("OPACITY_MASK","float show=step(.15,saturate(NightLights)); float mist=sin(WP.z*.93+WP.x*.32)*sin(WP.y*.81-WP.z*.16); float broken=smoothstep(-.55,.34,mist+lerp(.4,0.,saturate((WP.z-220.)/630.))); return lerp(1.,show*broken,SprayNightOnly);","WP NightLights SprayNightOnly")
        g.output("EMISSIVE_COLOR","float sparkle=.56+.44*pow(abs(sin(WP.z*.32+WP.x*.27)*cos(WP.y*.11-WP.z*.007)),2.); return saturate(NightLights)*NightEmissiveScale*Underlight.rgb*UnderlightNits*lerp(1.,sparkle,SprayNightOnly);","WP NightLights NightEmissiveScale Underlight UnderlightNits SprayNightOnly",True)
    elif name in ("M_LmSolid","M_LmMetal","M_LmHeightWash","M_LmSculptureUplight","M_LmInteriorStone"):
        g.param("BaseColor",(.28,.29,.30))
        g.weather("NightLights")
        g.weather("NightEmissiveScale")
        g.param("FacadeWash",(1.,.54,.22))
        g.param("WashNits",0.)
        if name=="M_LmInteriorStone":
            g.inputs['Finish']=g.node(unreal.MaterialExpressionTextureCoordinate,-1250,coordinate_index=2)
            g.param("PierColor",(.62,.66,.69))
            g.param("LiningColor",(1.,.77,.53))
            g.param("DayLiningNits",2300.)
            g.param("NightLiningNits",57.)
            g.param("PierBounceNits",120.)
            g.output("EMISSIVE_COLOR","""
float w=saturate(Wetness);
float nl=smoothstep(.10,.85,saturate(NightLights));
float dayScale=lerp(1.,.30,w);
float ns=NightEmissiveScale;
float pier=step(.25,Finish.x)*(1.-step(.75,Finish.x));
float inner=step(.75,Finish.x);
float3 pierGlow=pier*PierColor.rgb*lerp(PierBounceNits*dayScale,PierBounceNits*.03*ns,nl);
float3 innerGlow=inner*LiningColor.rgb*lerp(DayLiningNits*dayScale,NightLiningNits*ns,nl);
float3 washGlow=BaseColor.rgb*FacadeWash.rgb*WashNits*nl*ns;
return pierGlow+innerGlow+washGlow;
""","Finish PierColor PierBounceNits Wetness NightLights NightEmissiveScale LiningColor DayLiningNits NightLiningNits BaseColor FacadeWash WashNits",True)
        elif name=="M_LmSculptureUplight":
            g.param("UplightDirection",(.22,.84,-.50))
            g.param("ShadowFill",.34)
            g.output("EMISSIVE_COLOR","float n=dot(normalize(N),normalize(UplightDirection.rgb)); float wrap=saturate(.22+.78*n); float show=saturate(NightLights)*NightEmissiveScale; return show*WashNits*BaseColor.rgb*FacadeWash.rgb*lerp(ShadowFill,1.,wrap);","N UplightDirection ShadowFill NightLights NightEmissiveScale WashNits BaseColor FacadeWash",True)
        elif name=="M_LmHeightWash":
            for k,v in dict(WashPeakZ=127.,WashDepth=14.,WashPeriod=0.,WashFloor=0.).items():g.param(k,v)
            g.output("EMISSIVE_COLOR","float dz=WashPeakZ-WP.z*.01; if(WashPeriod>0.01) dz=frac(dz/WashPeriod)*WashPeriod; float f=saturate(1-max(dz,0.)/max(.01,WashDepth)); return saturate(NightLights)*NightEmissiveScale*WashNits*FacadeWash.rgb*BaseColor.rgb*lerp(WashFloor,1.,f*f);","WP WashPeakZ WashDepth WashPeriod WashFloor NightLights NightEmissiveScale WashNits FacadeWash BaseColor",True)
        else:
            g.output("EMISSIVE_COLOR","float z=max(WP.z*.01,0.); float falloff=.50+.50*exp(-z*.038); float d=.89+.11*cos(UV.x*.85)*exp(-z*.05); return FacadeWash.rgb*WashNits*BaseColor.rgb*saturate(NightLights)*NightEmissiveScale*falloff*d;","WP UV FacadeWash WashNits BaseColor NightLights NightEmissiveScale",True)
        if name in ("M_LmSolid","M_LmHeightWash","M_LmInteriorStone"):
            for k,v in dict(JointSpacingU=1.2,JointSpacingV=.62,JointWidth=.012,JointDarken=.18,Variation=.045).items():
                g.param(k,v)
            stone_color="BaseColor.rgb"
            extra=""
            if name=="M_LmInteriorStone":
                stone_color="lerp(lerp(BaseColor.rgb,PierColor.rgb,step(.25,Finish.x)),LiningColor.rgb,step(.75,Finish.x))"
                extra=" Finish PierColor LiningColor"
            g.output("BASE_COLOR",WET+"""
float2 uv=float2(UV.x,1-UV.y);
float2 spacing=max(float2(JointSpacingU,JointSpacingV),.03);
float2 f=frac(uv/spacing), dist=min(f,1-f)*spacing;
float2 aa=clamp(fwidth(uv)*.5,.0005,spacing*.34);
float2 j=(1-smoothstep(max(0,JointWidth*.5-aa),JointWidth*.5+aa,dist))*saturate(JointWidth/.002);
float broad=.6*sin(uv.x*.43+sin(uv.y*.25))+.4*sin(uv.y*.68+uv.x*.17);
return """+stone_color+"""*(1-JointDarken*max(j.x,j.y))*(1+Variation*broad)*lerp(1,.66,w);
""","BaseColor UV JointSpacingU JointSpacingV JointWidth JointDarken Variation N WP Wetness WetResponse"+extra,True)
        else:
            g.param("BrushStrength",.05)
            g.output("BASE_COLOR",WET+"float grain=sin(UV.x*103)*exp(-min(50,fwidth(UV.x)*80)); return BaseColor.rgb*(1+BrushStrength*grain)*lerp(1,.82,w);","BaseColor UV BrushStrength N WP Wetness WetResponse",True)
    else:
        for k,v in dict(GlassColor=(.08,.13,.18),MullionColor=(.10,.10,.11),MullionSpacingU=1.5,MullionSpacingV=4.0,MullionWidth=.085,LightColor=(1.,.70,.40)).items():
            g.param(k,v)
        g.weather("NightLights")
        g.weather("NightEmissiveScale")
        if name=="M_LmGlass":
            for k,v in dict(SpandrelBottom=.76,SpandrelHeight=.22,SpandrelColor=(.055,.065,.074),LitShare=.21,LightNits=68.,PanelTilt=.028,TwilightSkyNits=0.).items():
                g.param(k,v)
            band="float spy=max(aa.y/spacing.y,.004); float vision=1-smoothstep(SpandrelBottom-spy,SpandrelBottom+spy,phase.y)*(1-smoothstep(SpandrelBottom+SpandrelHeight-spy,SpandrelBottom+SpandrelHeight+spy,phase.y));\n"
            g.output("BASE_COLOR",GRID+band+"return lerp(MullionColor.rgb,lerp(SpandrelColor.rgb,GlassColor.rgb*(.96+.08*hash),vision),pane);",GRID_KEYS+" SpandrelBottom SpandrelHeight SpandrelColor GlassColor MullionColor",True)
            g.output("EMISSIVE_COLOR",GRID+band+"""
float nl=saturate(NightLights);
float skyBase=max(TwilightSkyNits,2.2);
float sky=skyBase*nl*NightEmissiveScale*lerp(.65,.24,saturate(Wetness))*(.69+.31*abs(N.y));
float3 winTint=lerp(LightColor.rgb,float3(.84,.91,1.),step(.72,frac(hash*19.3))*.42);
float3 winGlow=winTint*LightNits*nl*NightEmissiveScale*step(hash,LitShare)*(.45+.55*frac(hash*37));
return (GlassColor.rgb*sky+winGlow)*vision*pane;
""",GRID_KEYS+" SpandrelBottom SpandrelHeight LightColor LightNits NightLights NightEmissiveScale LitShare GlassColor TwilightSkyNits Wetness N",True)
            g.output("NORMAL",GRID+"float tiltFade=1-smoothstep(.04,.22,max(aa.x,aa.y)); return normalize(float3((hash-.5)*PanelTilt*pane*tiltFade,(frac(hash*93.2)-.5)*PanelTilt*pane*tiltFade,1));",GRID_KEYS+" PanelTilt",True)
        else:
            g.inputs['V']=g.node(unreal.MaterialExpressionCameraVectorWS,-1250)
            for k,v in dict(SignBottom=.76,SignHeight=.18,SignColor=(.21,.17,.13),DayInterior=.7,NightInterior=43.).items():
                g.param(k,v)
            fascia="float sfy=max(aa.y/spacing.y,.004); float fascia=smoothstep(SignBottom-sfy,SignBottom+sfy,phase.y)*(1-smoothstep(SignBottom+SignHeight-sfy,SignBottom+SignHeight+sfy,phase.y));\n"
            interior="""
float incidence=clamp(abs(dot(N,V)),.08,1.);
float topGlow=smoothstep(.12,.92,phase.y);
float edgeFalloff=.88+.12*sin(phase.x*3.14159265);
float bayTone=.88+.20*hash;
float behind=(.26+.34*topGlow)*edgeFalloff*bayTone;
"""
            g.output("BASE_COLOR",GRID+fascia+interior+"float grazing=.08+.44*pow(1-incidence,3.5); float3 coated=lerp(GlassColor.rgb*(.46+.75*behind),float3(.19,.26,.32),grazing); return lerp(lerp(MullionColor.rgb,coated,pane),SignColor.rgb,fascia);",GRID_KEYS+" SignBottom SignHeight SignColor MullionColor GlassColor N V",True)
            g.output("EMISSIVE_COLOR",GRID+fascia+interior+"float nl=saturate(NightLights); return LightColor.rgb*(DayInterior*.20*(1.-nl)+NightInterior*nl*NightEmissiveScale)*pane*(1-fascia)*behind*(.82+.18*hash);",GRID_KEYS+" SignBottom SignHeight LightColor DayInterior NightInterior NightLights NightEmissiveScale N V",True)
    g.finish()
    return g.mat.get_path_name()

def main():
    collection=unreal.load_asset(MPC)
    if not isinstance(collection,unreal.MaterialParameterCollection):
        raise RuntimeError(MPC)
    return [build(name,collection) for name in ('M_LmSolid','M_LmGlass','M_LmMetal','M_LmShopfront','M_LmWater','M_LmClearGlass','M_LmHeightWash','M_LmSculptureUplight','M_LmInteriorStone')]

RESULT=main()

