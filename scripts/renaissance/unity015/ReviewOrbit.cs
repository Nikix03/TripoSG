using UnityEngine;

public class ReviewOrbit : MonoBehaviour
{
    public Vector3 center;
    public float height;
    float yaw, pitch, zoom = 1;

    public void View(float angle, float size)
    {
        yaw = angle;
        pitch = 0;
        zoom = size;
        Place();
    }

    void Place()
    {
        GetComponent<Camera>().orthographicSize = height * zoom * .56f;
        Vector3 target = center + Vector3.up * height * Mathf.Lerp(.41f, 0, Mathf.InverseLerp(.17f, 1, zoom));
        Quaternion rotation = Quaternion.Euler(pitch, yaw, 0);
        transform.SetPositionAndRotation(target - rotation * Vector3.forward * height * 3, rotation);
    }

    void Update()
    {
        if (Input.GetKeyDown(KeyCode.Alpha1)) View(0,1);
        if (Input.GetKeyDown(KeyCode.Alpha2)) View(90,1);
        if (Input.GetKeyDown(KeyCode.Alpha3)) View(180,1);
        if (Input.GetKeyDown(KeyCode.F)) View(0,.17f);
        if (Input.GetMouseButton(0))
        {
            yaw += Input.GetAxis("Mouse X") * 4;
            pitch = Mathf.Clamp(pitch - Input.GetAxis("Mouse Y") * 3, -70, 70);
        }
        zoom = Mathf.Clamp(zoom - Input.mouseScrollDelta.y * .065f, .17f, 1.2f);
        Place();
    }
}
