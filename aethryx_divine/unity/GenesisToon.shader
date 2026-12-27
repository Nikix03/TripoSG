Shader "AETHRYX/Genesis027"
{
    Properties
    {
        _Color("Tint",Color)=(1,1,1,1)
        _MainTex("Albedo",2D)="white"{}
        _Gloss("Gloss",Range(0,1))=0.1
    }
    SubShader
    {
        Tags {"RenderType"="Opaque"}
        Cull Off
        Pass
        {
            Tags {"LightMode"="ForwardBase"}
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"
            #include "Lighting.cginc"
            sampler2D _MainTex;
            float4 _Color;
            float _Gloss;
            struct Vertex {float4 pos:SV_POSITION; float2 uv:TEXCOORD0; float3 normal:TEXCOORD1; float3 eye:TEXCOORD2;};
            Vertex vert(appdata_base v)
            {
                Vertex o;
                o.pos = UnityObjectToClipPos(v.vertex);
                o.normal = UnityObjectToWorldNormal(v.normal);
                o.eye = WorldSpaceViewDir(v.vertex);
                o.uv = v.texcoord.xy;
                return o;
            }
            half4 frag(Vertex i):SV_Target
            {
                float3 n=normalize(i.normal), l=normalize(_WorldSpaceLightPos0.xyz), v=normalize(i.eye);
                half3 a=tex2D(_MainTex,i.uv).rgb*_Color.rgb;
                float diffuse=dot(l,n);
                half3 shade=lerp(half3(.69,.50,.62),half3(.93,.84,.90),smoothstep(-.42,.03,diffuse));
                shade=lerp(shade,half3(1,1,1),smoothstep(.12,.19,diffuse));
                half rim=pow(1-saturate(abs(dot(v,n))),4);
                half spec=smoothstep(.952,.99,dot(normalize(l+v),n))*_Gloss;
                return half4(a*shade*lerp(half3(1,1,1),_LightColor0.rgb,.35)+spec+rim*half3(.069,.04,.101),1);
            }
            ENDCG
        }
    }
}
