using UnityEngine;
using UnityEngine.UI;

public sealed class BadgeBoard : MonoBehaviour
{
    void Start()
    {
        Application.targetFrameRate = -1;
        QualitySettings.vSyncCount = 0;
        foreach (Button button in GetComponentsInChildren<Button>())
        {
            RectTransform badge = (RectTransform)button.transform;
            button.onClick.AddListener(() =>
            {
                badge.localRotation = Quaternion.Euler(0, 0, 18);
                badge.localScale = Vector3.one * .76f;
                Debug.Log("picked " + button.name);
            });
        }
    }
}
