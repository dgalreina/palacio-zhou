import { fileURLToPath } from 'node:url';
import { App, CfnOutput, Duration, RemovalPolicy, Stack } from 'aws-cdk-lib';
import { Architecture, FunctionUrlAuthType, HttpMethod, InvokeMode, Runtime } from 'aws-cdk-lib/aws-lambda';
import { NodejsFunction } from 'aws-cdk-lib/aws-lambda-nodejs';
import { LogGroup, RetentionDays } from 'aws-cdk-lib/aws-logs';
import { StringParameter } from 'aws-cdk-lib/aws-ssm';

// El servidor de las conversaciones: una Lambda con dirección propia. Las claves ya están en SSM: las de trainer y, para la voz que actúa, la de streetfight.

const raiz = fileURLToPath(new URL('..', import.meta.url));
const ORIGEN = 'https://dgalreina.github.io';
const CLAVE_ANTHROPIC = '/trainer/anthropic-api-key';
const CLAVE_GOOGLE = '/trainer/google-tts-api-key';
const CLAVE_GEMINI = '/streetfight/gemini-api-key';

const pila = new Stack(new App(), 'PrimaverasStack', {
  env: { account: process.env.CDK_DEFAULT_ACCOUNT, region: 'eu-west-1' },
});

const charla = new NodejsFunction(pila, 'Charla', {
  entry: `${raiz}servidor/lambda.ts`,
  projectRoot: raiz,
  depsLockFilePath: `${raiz}package-lock.json`,
  runtime: Runtime.NODEJS_22_X,
  architecture: Architecture.ARM_64,
  memorySize: 512,
  timeout: Duration.seconds(45),
  environment: { ORIGEN, CLAVE_ANTHROPIC, CLAVE_GOOGLE, CLAVE_GEMINI },
  bundling: { minify: true, loader: { '.md': 'text' } },
  logGroup: new LogGroup(pila, 'Registro', { retention: RetentionDays.TWO_WEEKS, removalPolicy: RemovalPolicy.DESTROY }),
});
for (const [id, parameterName] of Object.entries({ ClaveAnthropic: CLAVE_ANTHROPIC, ClaveGoogle: CLAVE_GOOGLE, ClaveGemini: CLAVE_GEMINI })) {
  StringParameter.fromSecureStringParameterAttributes(pila, id, { parameterName }).grantRead(charla);
}

const direccion = charla.addFunctionUrl({
  authType: FunctionUrlAuthType.NONE,
  invokeMode: InvokeMode.RESPONSE_STREAM,
  cors: { allowedOrigins: [ORIGEN], allowedMethods: [HttpMethod.GET, HttpMethod.POST], allowedHeaders: ['content-type'], maxAge: Duration.hours(24) },
});
new CfnOutput(pila, 'Direccion', { value: direccion.url });
