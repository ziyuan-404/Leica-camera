package g2;
public final class a {
    public static final Global GLOBAL = new Global();
    public static Global g(){return GLOBAL;}
    public static final class Global { public int face; public boolean error; public int C(){ if(error)throw new RuntimeException(); return face; } }
}
