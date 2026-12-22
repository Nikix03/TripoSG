Shader "Aethryx/Anime HD" {
 Properties {
  _MainTex ("Pigment", 2D) = "white" {}
  _Rough ("Roughness", 2D) = "white" {}
  _BaseIris ("Iris without highlights", 2D) = "white" {}
  _Gaze ("Offset, highlights", Vector) = (0,0,1,0)
  _Color ("Color", Color) = (1,1,1,1)
  _Flags ("Vertex, skin, hair, eye", Vector) = (0,0,0,0)
  _Surface ("Roughness, specular, wrap, fill", Vector) = (.9,.28,.085,.095)
  _Accent ("Glint, rim, performance", Vector) = (1,.19,0,0)
 }
 SubShader {
  Tags { "RenderType"="Opaque" }
  Cull Off
  Pass {
   CGPROGRAM
   #pragma vertex vert
   #pragma fragment frag
   #include "UnityCG.cginc"
   struct Input { float4 pos:POSITION; float3 normal:NORMAL; float4 color:COLOR; float2 uv:TEXCOORD0; };
   struct Output { float4 pos:SV_POSITION; float3 tint:COLOR; float2 uv:TEXCOORD0; float3 normal:TEXCOORD1; };
   sampler2D _MainTex, _Rough, _BaseIris;
   float4 _Gaze;
   float4 _Color, _Flags, _Surface, _Accent;
   Output vert(Input v) {
    Output o;
    o.pos = UnityObjectToClipPos(v.pos);
    o.uv = v.uv;
    o.normal = UnityObjectToWorldNormal(v.normal);
    o.tint = lerp(_Color.rgb, v.color.rgb, _Flags.x);
    return o;
   }
   float4 frag(Output i):SV_Target {
    float2 uv = i.uv - _Flags.w*_Gaze.xy;
    float3 texel = tex2D(_MainTex,uv).rgb;
    if (_Flags.w>.5 && _Gaze.z<1)
        texel = lerp(tex2D(_BaseIris,uv).rgb,texel,_Gaze.z);
    // All generated PNGs are sampled as raw data. Decode pigment exactly once.
    float3 pigment = i.tint * GammaToLinearSpace(texel);
    // Soften the cheek and hair contrast for the display-referred review shader.
    pigment = lerp(pigment,float3(.98,.51,.44),.29*_Flags.y*(1-_Flags.x));
    pigment = lerp(pigment,float3(1,.59,.37),.16*_Flags.z*saturate(pigment.g*2));
    float3 n = normalize(i.normal);
    float3 view = normalize(UNITY_MATRIX_V[2].xyz);
    if (dot(n,view)<0) n = -n;
    float3 key = normalize(float3(-.47,.64,-.53)+view*.81);
    float d = dot(n,key);
    float shadow = smoothstep(-.38,.62,d + _Surface.z*_Flags.y);
    float3 light = lerp(float3(.59,.45,.54),float3(.93,.91,.92),shadow)+_Surface.w;
    float3 c = pigment * lerp(light,1.08,_Flags.w);
    if (_Accent.z < .5) {
        float rough = tex2D(_Rough,i.uv).r * _Surface.x;
        float rim = pow(1-saturate(dot(n,view)),3) * _Accent.y;
        float shine = pow(saturate(dot(n,normalize(view+key))),lerp(110,26,rough));
        float weight = _Surface.y * lerp(.14,.29*_Accent.x,_Flags.z);
        c += (1-_Flags.w)*(rim*float3(1,.61,.81)+shine*weight);
    }
    #ifdef UNITY_COLORSPACE_GAMMA
    c = LinearToGammaSpace(c);
    #endif
    return float4(c,1);
   }
   ENDCG
  }
 }
}
