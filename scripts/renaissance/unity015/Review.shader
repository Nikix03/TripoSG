Shader "Aethryx/Review" {
 Properties { _Color ("Color", Color) = (1,1,1,1) }
 SubShader {
  Cull Off
  Pass {
   CGPROGRAM
   #pragma vertex vert
   #pragma fragment frag
   #include "UnityCG.cginc"
   struct Vertex { float4 vertex:POSITION; float3 normal:NORMAL; float4 color:COLOR; };
   struct Output { float4 pos:SV_POSITION; float3 color:COLOR; };
   float4 _Color;
   Output vert(Vertex v) {
    Output o;
    o.pos = UnityObjectToClipPos(v.vertex);
    float light = .63 + .47 * saturate(dot(UnityObjectToWorldNormal(v.normal),normalize(float3(-.4,.6,-1))));
    o.color = v.color.rgb * _Color.rgb * light;
    #ifdef UNITY_COLORSPACE_GAMMA
    o.color = LinearToGammaSpace(o.color);
    #endif
    return o;
   }
   float4 frag(Output i):SV_Target { return float4(i.color,1); }
   ENDCG
  }
 }
}
