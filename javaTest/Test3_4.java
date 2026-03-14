public class Test3_4 {
    public static void main(String args[]){
        int n=1000;
        for (int i=1; i<=n; ++i){
            if(IsPerfectNumber(i)){
                System.out.println(i+" is a perfect number");
            }
        }
    }
    public static boolean IsPerfectNumber(int n){
        int sum=0;
        for(int i=1;i<n;++i){
            if(n%i==0){
                sum=sum+i;
            }
        }

        return sum==n;
    }
}