package in.spendright.replay;

import java.io.*;
import java.util.*;
import java.time.LocalDate;

public final class Checks {
    static void check(boolean pass) { if (!pass) throw new AssertionError(); }
    public static void main(String[] args) throws Exception {
        Campaigns db = new Campaigns(new FileInputStream(args[0]));
        check(db.total == 105 && db.groups.size() == 21);
        check(db.wins == Integer.parseInt(args[1]) && db.inside == Integer.parseInt(args[2]));
        for (List<Campaigns.Replay> group : db.groups.values()) {
            check(group.size()==5);
            for (int i=0; i<5; i++) {
                Campaigns.Replay r = group.get(i);
                check(r.start.equals(LocalDate.of(2019,6,10).plusDays(7*i)));
                check(r.low <= r.forecast && r.forecast <= r.high && r.maximum() > 0);
                check(r.candidates >= 10);
                check(r.window().endsWith("2019"));
                for (long v: r.views) check(v >= 0 && v <= r.maximum());
            }
        }
        check(Campaigns.indian(123456789).equals("12,34,56,789"));
        check(Campaigns.indian(123).equals("123"));
        String suffix = ":8000/?key=abcd1234";
        for (String host : new String[]{"192.168.1.10","10.0.0.4","172.16.1.1","172.31.0.250"})
            check(Campaigns.localLink("http://" + host + suffix));
        for (String host : new String[]{"example.com","192.168.1.3@other.org","10.0.0.1.evil","172.32.1.1",
                "172.15.1.1","192.168.7.256","192.168.001.2","10.0.0.01","127.0.0.1","169.254.0.1"})
            check(!Campaigns.localLink("http://" + host + suffix));
        String valid = "http://192.168.7.22" + suffix;
        for (String bad : new String[]{valid+"#extra",valid+"&a=1",valid.replace("8000","65536"),
                valid.replace("8000","0"),valid.replace("abcd","xyz"),valid.replace("http","file")})
            check(!Campaigns.localLink(bad));
        System.out.println("Verified all "+db.total+" rehearsal rows, "+db.wins+" wins, "+db.inside+" inside range, and LAN link checks.");
    }
}
