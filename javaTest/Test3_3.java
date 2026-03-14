public class Test3_3 {
    public static void main(String args[]){
        int n=20;
        System.out.println("sum(use for) is "+ForCalculate(n));
        System.out.println("sum(use do while) is "+DoWhileCalculate(n));
    }
    public static int Factorial(int n){
        int factorial=1;
        for(int i=1;i<=n;++i){
            factorial=factorial*i;
        }
        return factorial;
    }
    public static double ForCalculate(int n){
        double sum=0;
        for (int i=1;i<=n;++i){
            sum=sum+1.0/Factorial(i);
        }
        return sum;
    }
    public static double DoWhileCalculate(int n){
        double sum=0;
        int i=1;
        do {
            sum=sum+1.0/Factorial(i);
            ++i;
        }while(i<=n);
        return sum;
    }
}