package util;


public final class AreaChecker {
    private AreaChecker() {}

    public static boolean hit(double x, double y, double r) {
        if (x <= 0 && y >= 0) {
            return x >= -r && y <= r;
        }
        if (x >= 0 && y >= 0) {
            return x <= r && y <= (r - x) / 2;
        }
        if (x <= 0 && y <= 0) {
            return x * x + y * y <= r * r / 4;
        }
        return false;
    }
}
