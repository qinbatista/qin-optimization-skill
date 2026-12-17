using System;
using System.Collections;
using System.Reflection;
using NUnit.Framework;
using Qin.Unity.FramePacing;
using UnityEditor;
using UnityEngine;
using UnityEngine.TestTools;

public sealed class MobileFramePacingCases
{
    private const BindingFlags InstancePrivate = BindingFlags.Instance | BindingFlags.NonPublic;
    private const string NativeBridge = "Packages/com.qin.mobile-frame-pacing/Runtime/Plugins/iOS/QinDevicePerformance.mm";

    [Test]
    public void PackageImportsItsNativeBridgeForIOSOnly()
    {
        PluginImporter importer = AssetImporter.GetAtPath(NativeBridge) as PluginImporter;
        Assert.That(importer, Is.Not.Null);
        Assert.That(importer.GetCompatibleWithAnyPlatform(), Is.False);
        Assert.That(importer.GetCompatibleWithEditor(), Is.False);
        Assert.That(importer.GetCompatibleWithPlatform(BuildTarget.iOS), Is.True);
        Assert.That(importer.GetCompatibleWithPlatform(BuildTarget.Android), Is.False);
    }

    [Test]
    public void PolicyCoversAllTiersAndRetainsALowerTier()
    {
        DevicePressure overloaded = new DevicePressure(null, DevicePressureLevel.Normal, false, true);
        DevicePressure mildHeat = new DevicePressure(DevicePressureLevel.Mild, DevicePressureLevel.Normal, false, false);
        DevicePressure hotAndOverloaded = new DevicePressure(DevicePressureLevel.High, DevicePressureLevel.Normal, false, true);
        DevicePressure powerSaving = new DevicePressure(null, DevicePressureLevel.Normal, true, false);
        DevicePressure critical = new DevicePressure(null, DevicePressureLevel.Critical, null, false);

        Assert.That(FrameRatePolicy.Select(FrameRateTier.DeviceMaximum, default), Is.EqualTo(FrameRateTier.DeviceMaximum));
        Assert.That(FrameRatePolicy.Select(FrameRateTier.DeviceMaximum, mildHeat), Is.EqualTo(FrameRateTier.Fps120));
        Assert.That(FrameRatePolicy.Select(FrameRateTier.Fps120, mildHeat), Is.EqualTo(FrameRateTier.Fps120));
        Assert.That(FrameRatePolicy.Select(FrameRateTier.DeviceMaximum, overloaded), Is.EqualTo(FrameRateTier.Fps120));
        Assert.That(FrameRatePolicy.Select(FrameRateTier.Fps120, overloaded), Is.EqualTo(FrameRateTier.Fps60));
        Assert.That(FrameRatePolicy.Select(FrameRateTier.Fps60, hotAndOverloaded), Is.EqualTo(FrameRateTier.Fps30));
        Assert.That(FrameRatePolicy.Select(FrameRateTier.DeviceMaximum, powerSaving), Is.EqualTo(FrameRateTier.Fps60));
        Assert.That(FrameRatePolicy.Select(FrameRateTier.DeviceMaximum, critical), Is.EqualTo(FrameRateTier.Fps30));
        Assert.That(FrameRatePolicy.Select(FrameRateTier.Fps30, default), Is.EqualTo(FrameRateTier.Fps30));
        Assert.That(FrameRateLimiter.Target(FrameRateTier.DeviceMaximum, 119.88d), Is.EqualTo(120));
        Assert.That(FrameRateLimiter.Target(FrameRateTier.DeviceMaximum, double.NaN), Is.EqualTo(60));
        Assert.That(FrameRateLimiter.Target(FrameRateTier.Fps120, 60d), Is.EqualTo(120));
        Assert.That(FrameRateLimiter.FrameBudgetSeconds(120, 60d), Is.EqualTo(1d / 60d));
        Assert.That(FrameRateLimiter.FrameBudgetSeconds(60, 90d), Is.EqualTo(1d / 45d));
    }

    [TestCase(DevicePressureLevel.Mild, DevicePressureLevel.Normal, false)]
    [TestCase(DevicePressureLevel.Critical, DevicePressureLevel.Normal, false)]
    [TestCase(DevicePressureLevel.Normal, DevicePressureLevel.Critical, false)]
    [TestCase(DevicePressureLevel.Normal, DevicePressureLevel.Normal, true)]
    public void StepwiseDropsOncePerHoldAndKeepsTheFloor(DevicePressureLevel heat, DevicePressureLevel memory, bool power)
    {
        var policy = new StepwiseFrameRatePolicy(3d);
        var pressure = new DevicePressure(heat, memory, power, false);
        var tier = policy.Select(FrameRateTier.DeviceMaximum, pressure, 0d);
        Assert.That(tier, Is.EqualTo(FrameRateTier.DeviceMaximum));
        Assert.That(policy.Select(tier, pressure, 2.99d), Is.EqualTo(tier));
        tier = policy.Select(tier, pressure, 3d);
        Assert.That(tier, Is.EqualTo(FrameRateTier.Fps120));
        Assert.That(policy.Select(tier, pressure, 3d), Is.EqualTo(tier));
        tier = policy.Select(tier, pressure, 6d);
        Assert.That(tier, Is.EqualTo(FrameRateTier.Fps60));
        tier = policy.Select(tier, pressure, 9d);
        Assert.That(tier, Is.EqualTo(FrameRateTier.Fps30));
        Assert.That(policy.Select(tier, default, 15d), Is.EqualTo(tier));
        Assert.That(FrameRateLimiter.Target(FrameRateTier.DeviceMaximum, 144d), Is.EqualTo(144));
    }

    [Test]
    public void MonitorRejectsAHitchAndExpiresMemoryPressure()
    {
        using DevicePerformanceMonitor monitor = new DevicePerformanceMonitor();
        double time = 1d;
        DevicePressure snapshot = monitor.Sample(time, 5f, 1d / 60d);
        Assert.That(snapshot.HasSustainedFrameOverload, Is.False);

        for (int frame = 0; frame < 190; frame++)
        {
            time += 1d / 60d;
            snapshot = monitor.Sample(time, 1f / 60f, 1d / 60d);
        }
        Assert.That(snapshot.HasSustainedFrameOverload, Is.False);

        for (int frame = 0; frame < 150; frame++)
        {
            time += .025d;
            snapshot = monitor.Sample(time, .025f, 1d / 60d);
        }
        Assert.That(snapshot.HasSustainedFrameOverload, Is.True);

        MethodInfo record = typeof(DevicePerformanceMonitor).GetMethod("RecordMemoryWarning", InstancePrivate);
        record.Invoke(monitor, new object[] { DevicePressureLevel.High });
        record.Invoke(monitor, new object[] { DevicePressureLevel.Critical });
        Assert.That(monitor.Sample(time, 0f, 0d).Memory, Is.EqualTo(DevicePressureLevel.Critical));
        monitor.ResumeSampling();
        snapshot = monitor.Sample(time + 31d, 0f, 0d);
        Assert.That(snapshot.Memory, Is.EqualTo(DevicePressureLevel.Normal));
        Assert.That(snapshot.HasSustainedFrameOverload, Is.False);
    }

    [UnityTest]
    public IEnumerator ControllerUsesUnityTargetAndYieldsToAnotherWriter()
    {
        yield return new EnterPlayMode();

        int originalTarget = Application.targetFrameRate;
        GameObject host = null;
        GameObject duplicate = null;
        try
        {
            Application.targetFrameRate = -1;
            MobileFramePacing.BeginMode(FrameRateTier.Fps60, false);
            host = new GameObject("Frame Pacing Case");
            MobileFramePacing controller = host.AddComponent<MobileFramePacing>();
            Assert.That(Application.targetFrameRate, Is.EqualTo(60));

            duplicate = new GameObject("Duplicate");
            Assert.That(duplicate.AddComponent<MobileFramePacing>().enabled, Is.False);

            MobileFramePacing.BeginMode(FrameRateTier.Fps120);
            Assert.That(Application.targetFrameRate, Is.EqualTo(120));

            // Model a 120 Hz display and sustained slow frames in the real controller.
            typeof(MobileFramePacing).GetField("_displayRefreshRate", InstancePrivate).SetValue(controller, 120d);
            typeof(MobileFramePacing).GetField("_frameBudget", InstancePrivate).SetValue(controller, 1d / 120d);
            typeof(MobileFramePacing).GetField("_nextDisplayCheck", InstancePrivate).SetValue(controller, double.MaxValue);
            MethodInfo advance = typeof(MobileFramePacing).GetMethod("Advance", InstancePrivate);
            double now = Time.realtimeSinceStartupAsDouble;
            for (int frame = 0; frame < 190; frame++) advance.Invoke(controller, new object[] { now += .02d, .02f });
            Assert.That(Application.targetFrameRate, Is.EqualTo(60));

            for (int frame = 0; frame < 150; frame++) advance.Invoke(controller, new object[] { now += .025d, .025f });
            Assert.That(Application.targetFrameRate, Is.EqualTo(30));

            MobileFramePacing.BeginMode(FrameRateTier.Fps60, false);
            Assert.That(Application.targetFrameRate, Is.EqualTo(60));

            Application.targetFrameRate = 45;
            yield return null;
            yield return null;
            Assert.That(controller.enabled, Is.False);
            Assert.That(MobileFramePacing.CurrentTier, Is.Null);
            Assert.That(Application.targetFrameRate, Is.EqualTo(45));

            controller.enabled = true;
            Assert.That(controller.enabled, Is.False);
            Assert.That(Application.targetFrameRate, Is.EqualTo(45));
            Application.targetFrameRate = -1;
            controller.enabled = true;
            Assert.That(Application.targetFrameRate, Is.EqualTo(60));
            controller.enabled = false;
            Assert.That(Application.targetFrameRate, Is.EqualTo(-1));
        }
        finally
        {
            if (duplicate != null) UnityEngine.Object.Destroy(duplicate);
            if (host != null) UnityEngine.Object.Destroy(host);
            Application.targetFrameRate = originalTarget;
        }

        yield return new ExitPlayMode();
    }
}
