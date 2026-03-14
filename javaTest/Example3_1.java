public class Example3_1{
    public static void main(String args[]){
        int n=10;
        long sum=0;
        for(int i=1; i<=n; ++i){
            int factorial=1;
            for(int j=1; j<=i; ++j){
                factorial=factorial*j;
            }
            sum=sum+factorial;
        }
        System.out.println("answer="+sum);
    }
}