package in.spendright.replay;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.*;
import java.util.regex.Pattern;

/** Pure Java, so the signed build can exercise every record without an emulator. */
final class Campaigns {
    static final String[] PLANS = {"Spend It Right", "Simple planner", "Most followed"};
    static final DateTimeFormatter DAY = DateTimeFormatter.ofPattern("d MMM", Locale.ENGLISH);
    static final class Replay {
        final String brief;
        final LocalDate start;
        final int candidates;
        final long[] views;
        final double low, forecast, high;

        Replay(String[] cells) {
            brief = cells[0];
            start = LocalDate.parse(cells[1]);
            candidates = Integer.parseInt(cells[2]);
            views = new long[]{Long.parseLong(cells[3]), Long.parseLong(cells[4]), Long.parseLong(cells[5])};
            low = Double.parseDouble(cells[6]);
            forecast = Double.parseDouble(cells[7]);
            high = Double.parseDouble(cells[8]);
        }
        long maximum() { return Math.max(views[0], Math.max(views[1], views[2])); }
        boolean inside() { return low <= views[0] && views[0] <= high; }
        String window() { return start.format(DAY) + " – " + start.plusDays(27).format(DAY) + " " + start.getYear(); }
    }

    final Map<String,List<Replay>> groups = new TreeMap<>();
    int total, wins, ties, inside;
    double gain, lower, upper;

    Campaigns(InputStream input) throws IOException {
        try (BufferedReader file = new BufferedReader(new InputStreamReader(input, StandardCharsets.UTF_8))) {
            String[] header = file.readLine().split("\\t");
            gain = Double.parseDouble(header[0]);
            lower = Double.parseDouble(header[1]);
            upper = Double.parseDouble(header[2]);
            for (String row; (row = file.readLine()) != null; ) {
                Replay r = new Replay(row.split("\\t"));
                List<Replay> list = groups.get(r.brief);
                if (list == null) { list = new ArrayList<>(); groups.put(r.brief, list); }
                list.add(r);
                total++;
                if (r.views[0] > r.views[2]) wins++;
                if (r.views[0] == r.views[2]) ties++;
                if (r.inside()) inside++;
            }
        }
    }

    // Only accept the exact private IPv4 link printed by --phone.
    // No userinfo, public hosts, arbitrary paths, extra queries or encoded characters.
    private static final Pattern LOCAL = Pattern.compile(
        "http://(?:10\\.\\d{1,3}|192\\.168|172\\.(?:1[6-9]|2[0-9]|3[01]))\\.\\d{1,3}\\.\\d{1,3}:[1-9]\\d{0,4}/\\?key=[0-9a-f]{8}");
    static boolean localLink(String url) {
        if (url.length() > 64 || !LOCAL.matcher(url).matches()) return false;
        int colon = url.lastIndexOf(':');
        for (String part : url.substring(7, colon).split("\\.")) {
            if ((part.length() > 1 && part.startsWith("0")) || Integer.parseInt(part) > 255) return false;
        }
        int port = Integer.parseInt(url.substring(colon + 1, url.indexOf('/', colon)));
        return port <= 65535;
    }

    static String indian(long value) {
        String s = Long.toString(value);
        for (int i = s.length() - 3; i > 0; i -= 2) s = s.substring(0,i) + "," + s.substring(i);
        return s;
    }
}
