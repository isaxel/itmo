package model;

import lombok.Getter;

import java.io.Serial;
import java.io.Serializable;
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;


public class PointResult implements Serializable {
    @Serial
    private static final long serialVersionUID = 1L;
    private static final DateTimeFormatter FMT =
            DateTimeFormatter.ofPattern("dd.MM.yyyy HH:mm:ss").withZone(ZoneId.systemDefault());

    @Getter
    private final double x;
    @Getter
    private final double y;
    @Getter
    private final int r;
    @Getter
    private final boolean hit;
    private final long timestamp;
    private final long execNanos;

    public PointResult(double x, double y, int r, boolean hit, long timestamp, long execNanos) {
        this.x = x;
        this.y = y;
        this.r = r;
        this.hit = hit;
        this.timestamp = timestamp;
        this.execNanos = execNanos;
    }

    public String getTime() { return FMT.format(Instant.ofEpochMilli(timestamp)); }
    public long getExecMicros() { return execNanos / 1000; }
}
