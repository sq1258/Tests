public class Example3_2{
    public static void main(String args[]){
        for(int i=1; i<=100; ++i){
            if(IsPrime(i)){
                System.out.println(i+" is a prime number");
            }
        }
    }
    public static boolean IsPrime(int n){
        boolean flag=true;
        for(int i=2; i<n; ++i){
            if(n%i==0){
               flag=false;
            }
        }
        return flag;
    }
}