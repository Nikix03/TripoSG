using System;
using UnityEngine;

// Inverse of the 017 aperture chart. All motion takes place on an instance of
// the imported mesh. Vertex order may change on import, the UV grid may not.
sealed class SurfaceGaze
{
    const int X = 104, Y = 56;
    readonly MeshFilter filter;
    readonly Mesh source, mesh;
    readonly Vector3[] rest, current, left, right, up, down;
    readonly Vector2[] uv;

    public SurfaceGaze(MeshRenderer renderer, int side)
    {
        filter = renderer.GetComponent<MeshFilter>();
        source = filter.sharedMesh;
        mesh = filter.mesh;
        mesh.MarkDynamic();
        rest = mesh.vertices;
        uv = mesh.uv;
        int n = rest.Length;
        current = new Vector3[n];
        left = new Vector3[n];
        right = new Vector3[n];
        up = new Vector3[n];
        down = new Vector3[n];
        var indices = new Vector2Int[n];
        var grid = new Vector3[X+1,Y+1];
        var filled = new bool[X+1,Y+1];
        for (int k=0;k<n;k++)
        {
            float t = ((uv[k].x-.5f)*40*side-.14f)/11.47f;
            float v = ((.5f-uv[k].y)*28+.98f*t)/12.2f+.54f;
            int i = Mathf.RoundToInt((t+1)*X/2), j = Mathf.RoundToInt(v*Y);
            if (i<0 || i>X || j<0 || j>Y) throw new ArgumentException("Invalid aperture chart");
            indices[k] = new Vector2Int(i,j);
            grid[i,j] = rest[k];
            filled[i,j] = true;
        }
        for (int i=0;i<=X;i++)
        for (int j=0;j<=Y;j++)
        {
            if (filled[i,j]) continue;
            // An importer can omit coincident vertices at the two corners.
            int q = 0;
            while (q<=Y && !filled[i,q]) q++;
            if (q>Y || (i!=0 && i!=X)) throw new ArgumentException("Incomplete aperture chart");
            grid[i,j] = grid[i,q];
        }
        for (int k=0;k<n;k++)
        {
            int i = indices[k].x, j = indices[k].y;
            float dx = .119f*side*4*i*(1-i/(float)X);
            float dy = .099f*4*j*(1-j/(float)Y);
            left[k] = Sample(grid,i-dx,j)-rest[k];
            right[k] = Sample(grid,i+dx,j)-rest[k];
            up[k] = Sample(grid,i,j-dy)-rest[k];
            down[k] = Sample(grid,i,j+dy)-rest[k];
        }
    }

    static Vector3 Sample(Vector3[,] grid, float x, float y)
    {
        int i = Mathf.Min((int)x,X-1), j = Mathf.Min((int)y,Y-1);
        return Vector3.Lerp(Vector3.Lerp(grid[i,j],grid[i+1,j],x-i),
                            Vector3.Lerp(grid[i,j+1],grid[i+1,j+1],x-i),y-j);
    }

    public void Set(float x, float y)
    {
        var h = x<0 ? left : right;
        var v = y<0 ? down : up;
        for (int k=0;k<rest.Length;k++)
            current[k] = rest[k] + Mathf.Abs(x)*h[k] + Mathf.Abs(y)*v[k];
        mesh.vertices = current;
        mesh.RecalculateNormals();
    }

    public float Verify()
    {
        var positions = mesh.vertices;
        var chart = mesh.uv;
        float peak = 0;
        for (int k=0;k<rest.Length;k++)
        {
            if (uv[k]!=chart[k]) throw new InvalidOperationException("UV drift");
            var delta = filter.transform.TransformVector(positions[k]-rest[k]);
            peak = Mathf.Max(peak,delta.magnitude);
        }
        return peak*1000;
    }

    public void Release()
    {
        if (filter) filter.sharedMesh = source;
        UnityEngine.Object.Destroy(mesh);
    }
}
