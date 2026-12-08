package com.kobbin.leicaflavor;

public final class M10RDeviceSupportHostTest {
    private static int checks;
    private static final String[][] ALLOWED = {
            {"pandora", "OS4.0.5.0.XBLCNXM"},
            {"pandora", "OS4.0.6.0.XBLCNXM"},
            {"myron", "OS4.0.6.0.XPMCNXM"},
            {"popsicle", "OS4.0.6.0.XPBCNXM"},
            {"pudding", "OS4.0.5.0.XPCCNXM"},
            {"pudding", "OS4.0.6.0.XPCCNXM"}
    };
    private static final String[] DEVICES = {"pandora", "myron", "popsicle", "pudding"};
    private static final String[] FIRMWARES = {
            "OS4.0.5.0.XBLCNXM", "OS4.0.6.0.XBLCNXM", "OS4.0.6.0.XPMCNXM",
            "OS4.0.6.0.XPBCNXM", "OS4.0.5.0.XPCCNXM", "OS4.0.6.0.XPCCNXM"
    };

    public static void main(String[] args) {
        for (String[] tuple : ALLOWED) {
            check(M10RDeviceSupport.supported("nezha", tuple[0], tuple[0], tuple[1]),
                    "exact compatibility tuple opens: " + tuple[0] + "/" + tuple[1]);
        }

        // Exhaust every product-by-incremental pair: only exact table rows may pass.
        for (String device : DEVICES) {
            for (String firmware : FIRMWARES) {
                check(M10RDeviceSupport.supported("nezha", device, device, firmware) == allowed(device, firmware),
                        "exact matrix cell: " + device + "/" + firmware);
            }
        }

        // Every cross-device physical/product mismatch rejects, in both directions.
        for (String[] tuple : ALLOWED) {
            String device = tuple[0], firmware = tuple[1];
            for (String other : DEVICES) {
                if (device.equals(other)) continue;
                check(!M10RDeviceSupport.supported("nezha", other, device, firmware),
                        "wrong actual device rejected: " + other + " vs " + device);
                check(!M10RDeviceSupport.supported("nezha", device, other, firmware),
                        "wrong product device rejected: " + device + " vs " + other);
            }
            for (String wrong : FIRMWARES) {
                if (allowed(device, wrong)) continue;
                check(!M10RDeviceSupport.supported("nezha", device, device, wrong),
                        "cross-firmware rejected: " + device + "/" + wrong);
            }
        }

        String[] wrongReported = {null, "", "pandora", "myron", "popsicle", "pudding", "Nezha", "nezha "};
        for (String[] tuple : ALLOWED) {
            for (String reported : wrongReported)
                check(!M10RDeviceSupport.supported(reported, tuple[0], tuple[0], tuple[1]),
                        "reported identity must remain exact nezha");
        }

        for (String[] tuple : ALLOWED) {
            check(!M10RDeviceSupport.supported("nezha", null, tuple[0], tuple[1]), "null actual rejected");
            check(!M10RDeviceSupport.supported("nezha", tuple[0], null, tuple[1]), "null product rejected");
            check(!M10RDeviceSupport.supported("nezha", tuple[0], tuple[0], null), "null firmware rejected");
            check(!M10RDeviceSupport.supported("nezha", tuple[0], tuple[0], tuple[1] + ".1"),
                    "firmware suffix rejected");
            check(!M10RDeviceSupport.supported("nezha", tuple[0], tuple[0], tuple[1].toLowerCase()),
                    "firmware case variant rejected");
        }
        System.out.println("M10RDeviceSupportHostTest PASS checks=" + checks);
    }

    private static boolean allowed(String device, String firmware) {
        for (String[] row : ALLOWED)
            if (row[0].equals(device) && row[1].equals(firmware)) return true;
        return false;
    }

    private static void check(boolean condition, String message) {
        checks++;
        if (!condition) throw new AssertionError(message);
    }
}
