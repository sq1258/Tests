interface Chan{
    void ChanSha(String s);
}
interface Wa{
    void WaShi(String s);
}
class ChanZi implements Chan{
    public void ChanSha(String s){
        System.out.println(s);
    }
}
class DuoGongNengGongJv implements Chan{
    public void ChanSha(String s){
        System.out.println(s);
    }
}
public class Test4_5{
    public static void main(String args[]){
        Chan c;
        c=new ChanZi();
        c.ChanSha("YongChanZiChanSha");
        c=new DuoGongNengGongJv();
        c.ChanSha("YongDuoGongNengGongJvChanSha");
    }
}