public class calculate {
    public static void main(String[] arg){
        int a=2,b=16;
        int c=0,d=0,e=0,f=0;
        c=a*b;
        d=b<<1;
        //b<<1表示b带符号左移1位
        e=a^b;
        //a^b表示a与b按位进行异或运算
        f=a|b;
        //a|b表示a与b按位进行或运算
        System.out.println("c的值为："+c+"\nd的值为："+d+"\ne的值为："+e+"\nf的值为："+f);
    }
    
    public int Multiply(int a,int b){
        // 使用位运算实现乘法
        int result=0;
        result=a << (int) (Math.log(b) / Math.log(2));
        return result;
    }
    /*    
        // 使用位运算实现除法
        int dividend = 10;
        int divisor = 2;
        int quotient = dividend >> (int) (Math.log(divisor) / Math.log(2));
        System.out.println("dividend / divisor = " + quotient);
        return 0;
    */
}
