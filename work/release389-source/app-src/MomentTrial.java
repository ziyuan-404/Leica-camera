package com.kobbin.leicaflavor;

import java.util.LinkedHashSet;
import java.util.Set;
import java.util.LinkedHashMap;
import java.util.Map;

/** One shared three-result ledger; task IDs survive editor recreation and retry. */
final class MomentTrial {
    int used;
    final Map<String,String> modes=new LinkedHashMap<>();
    final Set<String> pending=new LinkedHashSet<>();
    final Set<String> finished=new LinkedHashSet<>();
    final Set<String> reservations=new LinkedHashSet<>();
    // The quota category stays readable by older builds; the original task retains its real style.
    static String quotaMode(String mode){return "M10R".equals(mode)?"M9":mode;}
    boolean reserve(String id){if(remaining()==0||id==null||id.isEmpty())return false;return !pending.contains(id)&&reservations.add(id);}
    void accepted(String reservation,String task){
        if(!reservations.remove(reservation)||task==null||task.isEmpty())throw new IllegalArgumentException("Invalid task");
        pending.add(task);
    }
    boolean finish(String id,boolean success){if(reservations.remove(id))return true;if(!pending.remove(id))return false;if(success){used++;finished.add(id);}return true;}
    int remaining(){return Math.max(0,3-used-pending.size()-reservations.size());}
    String encode(){StringBuilder out=new StringBuilder("1\n"+used);for(Map.Entry<String,String> entry:modes.entrySet())out.append("\nK:").append(entry.getValue()).append(":").append(entry.getKey());for(String id:finished)out.append("\nS:").append(id);for(String id:pending)out.append("\nP:").append(id);return out.toString();}
    static MomentTrial decode(String value){
        String[] fields=value.split("\n",-1);if(fields.length<2||!fields[0].equals("1"))throw new IllegalArgumentException();
        MomentTrial result=new MomentTrial();result.used=Integer.parseInt(fields[1]);
        if(result.used<0||result.used>3)throw new IllegalArgumentException();
        for(int i=2;i<fields.length;i++){
            if(fields[i].length()<3)throw new IllegalArgumentException();String id=fields[i].substring(2);
            if(fields[i].startsWith("K:")){String[] mode=id.split(":",2);if(mode.length!=2||(!mode[0].equals("M3")&&!mode[0].equals("M9"))||mode[1].isEmpty()||result.modes.put(mode[1],mode[0])!=null)throw new IllegalArgumentException();continue;}
            Set<String> set=fields[i].startsWith("P:")?result.pending:fields[i].startsWith("S:")?result.finished:null;
            if(set==null||!set.add(id))throw new IllegalArgumentException();
        }
        if(result.used!=result.finished.size()||result.used+result.pending.size()>3)throw new IllegalArgumentException();
        for(String id:result.pending)if(result.finished.contains(id))throw new IllegalArgumentException();return result;
    }
    private static void check(boolean value){if(!value)throw new AssertionError();}
    public static void main(String[] args){
        MomentTrial t=new MomentTrial();check(t.reserve("m3"));check(t.reserve("m9"));check(t.reserve("cancel"));check(!t.reserve("fourth"));
        t.accepted("m3","client_1");t.modes.put("client_1","M3");check(t.finish("cancel",false));check(t.used==0);check(t.reserve("retry"));
        t.accepted("m9","m9");t.modes.put("m9",quotaMode("M9"));t.accepted("retry","retry");t.modes.put("retry",quotaMode("M10R"));t=decode(t.encode());check("M9".equals(t.modes.get("m9"))&&"M9".equals(t.modes.get("retry")));check(t.finish("client_1",true));check(!t.finish("client_1",true));check(t.used==1);check("M3".equals(t.modes.get("client_1")));
        check(t.finish("m9",true));check(t.finish("retry",false));check(t.used==2);check(t.reserve("third"));
        t.accepted("third","third");t.modes.put("third",quotaMode("M10R"));t=decode(t.encode());check("M9".equals(t.modes.get("third")));check(t.finish("third",true));check(t.used==3);check(!t.reserve("fourth"));check(t.remaining()==0);
        for(String invalid:new String[]{"","1\n4","1\n-1","1\n2\na\nb","1\n0\na\na","1\n0\n","1\n0\nK:UNKNOWN:task"}){boolean rejected=false;try{decode(invalid);}catch(RuntimeException e){rejected=true;}check(rejected);}
        System.out.println("MomentTrial: shared quota, reservations, cancel/error, restart, duplicate success and invalid state PASS");
    }
}
